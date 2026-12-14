"""Refresh environment records and check prefixes plus editable installs."""
import json
import os
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent


def main():
    env = dict(os.environ)
    for k in ['PYTHONPATH', 'PYTHONHOME']:
        env.pop(k, None)
    env['PYTHONNOUSERSITE'] = '1'
    statuses = []
    for name in ['s2j', 'sudowoodo', 'SMUTF', 'PALADIN']:
        prefix = BASE / 'environments' / name
        if not (prefix / 'conda-meta/history').exists():
            statuses.append({'module': name, 'status': 'not_ready'})
            continue
        python = prefix / 'bin/python'
        record = BASE / 'environment_records' / name
        codes = {}
        for file, cmd in {
            'pip-freeze.txt': [str(python), '-m', 'pip', 'freeze', '--all'],
            'pip-check.txt': [str(python), '-m', 'pip', 'check'],
            'runtime.json': [str(python), '-c', 'import sys,site,json; print(json.dumps(dict(executable=sys.executable,prefix=sys.prefix,version=sys.version,path=sys.path,user_site_enabled=site.ENABLE_USER_SITE),indent=2))'],
        }.items():
            r = subprocess.run(cmd, cwd=BASE, env=env, capture_output=True, text=True)
            (record / file).write_text(r.stdout)
            codes[file] = r.returncode
        freeze = (record / 'pip-freeze.txt').read_text()
        runtime = json.loads((record / 'runtime.json').read_text())
        external_paths = [p for p in runtime['path'] if p and str(BASE.parent) in p and str(BASE) not in p]
        okay = (not external_paths and not any(s.startswith('-e ') for s in freeze.splitlines())
                and not runtime['user_site_enabled'] and Path(runtime['prefix']) == prefix
                and all(v == 0 for v in codes.values()))
        statuses.append({'module': name, 'status': 'passed' if okay else 'review_required',
                         'external_repository_paths': external_paths, 'checks': codes})
    (BASE / 'environment_records/isolation_verification.json').write_text(json.dumps(statuses, indent=2))
    print(json.dumps(statuses, indent=2))


if __name__ == '__main__':
    main()
