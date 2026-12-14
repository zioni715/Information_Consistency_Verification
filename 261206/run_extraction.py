"""261206 extraction adapter. Default is offline preflight; --execute calls API.

Run with python3 261206/run_in_environment.py s2j 261206/run_extraction.py.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

BASE = Path(__file__).resolve().parent
MODULE = BASE / 'modules/schema_to_json'
sys.path.insert(0, str(MODULE))
import run_experiment as core


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2))


def main():
    expected_prefix = (BASE / 'environments/s2j').resolve()
    if Path(sys.prefix).resolve() != expected_prefix or not sys.flags.no_user_site:
        raise RuntimeError('Use run_in_environment.py with the dedicated 261206 s2j environment.')
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--job', action='append')
    args = parser.parse_args()
    config = json.loads((BASE / 'protocol/execution_config_proposal.json').read_text())
    jobs = [json.loads(p.read_text()) for p in sorted((BASE / 'input/jobs').glob('*.json'))]
    if args.job:
        jobs = [j for j in jobs if j['id'] in args.job]
        assert set(args.job) == {j['id'] for j in jobs}, 'Unknown job ID'
    assert jobs and core.HERE.resolve() == MODULE.resolve()
    audit = json.loads((BASE / 'input/preparation_audit.json').read_text())
    for m in audit['source_files']:
        assert hashlib.sha256((BASE / m['file']).read_bytes()).hexdigest() == m['sha256']
    for entry in json.loads((BASE / 'protocol/extraction_source_manifest.json').read_text()):
        assert hashlib.sha256((BASE.parent / entry['copy']).read_bytes()).hexdigest() == entry['sha256']
    encoding = core.tiktoken.get_encoding('cl100k_base')
    template = (MODULE / 'construction_template.txt').read_text()
    checked = []
    for j in jobs:
        assert j['cell_list_gold'] == []
        # Offline prompt construction never loads existing prediction state.
        task = core.ConstructionItem(j['id'], j, str(BASE / 'preflight/empty_state'))
        assert not task.cell_list_pred, 'Preflight must not resume predictions'
        prompt = task.prompt_wrap(template, encoding, config['max_tokens'], 110000)
        dest = BASE / 'preflight/prompts' / f'{j["id"]}.txt'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(prompt)
        checked.append({'id': j['id'], 'targets': len(task.cells_extracted),
                        'prompt_tokens': len(encoding.encode(prompt)),
                        'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest()})
    write(BASE / 'preflight/extraction.json', {
        'status': 'passed', 'api_calls': 0, 'jobs': checked,
        'python_executable': sys.executable, 'environment_prefix': sys.prefix,
        'user_site_disabled': bool(sys.flags.no_user_site),
        'model': config['extraction_model'], 'output_root': str(MODULE / 'runs'),
        'source_hashes_verified': True, 'copied_code_hashes_verified': True})
    if not args.execute:
        print('Offline preflight passed. No API calls. Use --execute for actual extraction.')
        return
    # Only the explicit execution path reads the key, never serializes it.
    core.load_dotenv(BASE.parent / '.env')
    core.openai.api_key = os.environ.get('OPENAI_API_KEY')
    if not core.openai.api_key:
        raise RuntimeError('OPENAI_API_KEY is not configured')
    options = SimpleNamespace(model=config['extraction_model'], max_passes=config['max_passes'],
                              max_tokens=config['max_tokens'])
    write(MODULE / 'execution_status.json', {'status': 'running', 'jobs': checked})
    def run_recorded(job):
        started_at = datetime.now(timezone.utc).isoformat()
        started = time.monotonic()
        result = core.run_job(job, options)
        responses = []
        for p in sorted((MODULE / 'runs' / job['id']).glob('pass_*_response.json')):
            data = json.loads(p.read_text())
            responses.append({'file': p.name, 'response_id': data.get('id'),
                              'returned_model': data.get('model'), 'usage': data.get('usage'),
                              'finish_reasons': [c.get('finish_reason') for c in data.get('choices', [])]})
        write(MODULE / 'runs' / job['id'] / 'execution_metadata.json', {
            'started_at_utc': started_at, 'finished_at_utc': datetime.now(timezone.utc).isoformat(),
            'wall_seconds': time.monotonic() - started, 'requested_model': options.model,
            'python_executable': sys.executable, 'environment_prefix': sys.prefix,
            'input_sha256': hashlib.sha256(json.dumps(job, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
            'responses': responses, 'note': 'wall time includes retries; saved responses count only successful API returns.'})
        return result
    with concurrent.futures.ThreadPoolExecutor(max_workers=config['workers']) as pool:
        results = list(pool.map(run_recorded, jobs))
    write(MODULE / 'execution_status.json', {
        'status': 'completed' if all(r['complete'] for r in results) else 'incomplete',
        'results': results, 'model': options.model})


if __name__ == '__main__':
    main()
