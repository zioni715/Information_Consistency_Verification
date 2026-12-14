"""Resumable pilot. Default validates offline; --execute explicitly enables API."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

BASE = Path(__file__).resolve().parents[1]
PILOT = BASE / 'baseline_review/matchgpt_pilot'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True).encode()


def save(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_bytes(encode(value))
    tmp.replace(path)


def parse_label(text, condition, finish_reason):
    if finish_reason != 'stop':
        return {'status': 'truncated' if finish_reason == 'length' else 'non_stop_finish', 'label': None}
    if not isinstance(text, str):
        return {'status': 'invalid', 'label': None}
    text = text.strip()
    if text.endswith('.'):
        text = text[:-1].strip()
    allowed = {'yes': 'Yes', 'no': 'No'}
    if condition == 'P1_quantity_task':
        allowed['unknown'] = 'Unknown'
    label = allowed.get(text.casefold())
    return {'status': ('abstained' if label == 'Unknown' else 'valid') if label else 'invalid', 'label': label}


def load_inputs():
    config_bytes = (PILOT/'config.json').read_bytes()
    request_bytes = (PILOT/'requests.jsonl').read_bytes()
    cfg = json.loads(config_bytes)
    rows = [json.loads(s) for s in request_bytes.splitlines() if s.strip()]
    assert len(rows) == cfg['total_planned_requests']
    assert len({(r['condition'], r['pair_id']) for r in rows}) == len(rows)
    assert dict(Counter(r['condition'] for r in rows)) == {c: cfg['pairs_per_condition'] for c in cfg['conditions']}
    for name, sha in cfg['source_hashes'].items():
        if digest((BASE/name).read_bytes()) != sha:
            raise RuntimeError('Upstream input changed: ' + name)
    identity = {'config_sha256': digest(config_bytes), 'requests_sha256': digest(request_bytes),
                'runner_sha256': digest(Path(__file__).read_bytes())}
    return cfg, rows, identity


def payload(cfg, row):
    return {'model': cfg['model_proposal'], 'temperature': cfg['temperature'],
            'max_tokens': cfg['max_output_tokens'],
            'messages': [{'role': 'user', 'content': row['prompt']}]}


def summarize(out, rows):
    counts = Counter()
    usage = Counter()
    for row in rows:
        folder = out/row['condition']/row['pair_id']
        result = folder/'result.json'
        if result.exists():
            obj = json.loads(result.read_text()); counts[row['condition']+':'+obj['status']] += 1
        else:
            counts[row['condition']+(':uncertain' if (folder/'inflight.json').exists() else ':pending')] += 1
        raw = folder/'response.json'
        if raw.exists():
            for k,v in (json.loads(raw.read_text()).get('usage') or {}).items():
                if isinstance(v,int): usage[k] += v
    result={'counts':dict(counts),'recorded_usage':dict(usage),'planned':len(rows),
            'note':'No quality metrics: gold labels are not loaded by runner.'}
    save(out/'summary.json',result)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--execute',action='store_true')
    p.add_argument('--limit',type=int,default=0,help='Maximum new calls; 0 means all pending')
    args=p.parse_args()
    if args.limit < 0: p.error('--limit must be nonnegative')
    cfg,rows,identity=load_inputs()
    expected_prefix=BASE/'environments/s2j'
    if args.execute and Path(sys.prefix).resolve()!=expected_prefix.resolve():
        raise RuntimeError('Use the experiment s2j launcher; no package installation is needed.')
    if not args.execute:
        report={'status':'offline_validated_no_api','planned':len(rows),'identity':identity,
                'runtime':{'python':sys.version,'executable':sys.executable,'prefix':sys.prefix},
                'sample_payload':payload(cfg,rows[0])}
        save(PILOT/'dry_run_validation.json',report)
        print(json.dumps({'status':report['status'],'planned':len(rows)})); return
    import requests
    from dotenv import load_dotenv
    load_dotenv(BASE.parent/'.env')
    key=os.environ.get('OPENAI_API_KEY')
    if not key: raise RuntimeError('OPENAI_API_KEY missing')
    out=PILOT/'run_v1';out.mkdir(exist_ok=True)
    # Exclusive process lock; an interrupted lock is intentionally not silently removed.
    lock=out/'runner.lock'
    try: fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError: raise RuntimeError('Runner lock exists; check process and inflight records before recovery.')
    os.write(fd,str(os.getpid()).encode());os.close(fd)
    try:
        manifest=out/'manifest.json'
        if manifest.exists():
            if json.loads(manifest.read_text())['identity']!=identity:
                raise RuntimeError('Input or runner changed; existing run cannot be resumed.')
        else:
            save(manifest,{'identity':identity,'created_utc':datetime.now(timezone.utc).isoformat(),
                 'runtime':{'python':sys.version,'executable':sys.executable,'prefix':sys.prefix,
                            'requests':requests.__version__,'platform':platform.platform()},
                 'environment_record':'environment_records/s2j/pip-freeze.txt','automatic_retries':0})
        calls=0
        for row in rows:
            folder=out/row['condition']/row['pair_id'];folder.mkdir(parents=True,exist_ok=True)
            req=payload(cfg,row);req_sha=digest(encode(req))
            if (folder/'request.json').exists() and digest(encode(json.loads((folder/'request.json').read_text())))!=req_sha:
                raise RuntimeError('Request identity mismatch')
            if (folder/'response.json').exists():
                if not (folder/'result.json').exists():
                    raw=json.loads((folder/'response.json').read_text())
                    choice=raw.get('choices',[{}])[0]
                    save(folder/'result.json',parse_label(choice.get('message',{}).get('content'),row['condition'],choice.get('finish_reason')))
                continue
            if (folder/'result.json').exists(): continue # failed attempts also preserved
            if (folder/'inflight.json').exists():
                raise RuntimeError('Uncertain previous request: inspect inflight record; no automatic resubmission.')
            if args.limit and calls>=args.limit: break
            save(folder/'request.json',req)
            started=datetime.now(timezone.utc).isoformat();t=time.monotonic()
            save(folder/'inflight.json',{'started_utc':started,'request_sha256':req_sha})
            try:
                response=requests.post('https://api.openai.com/v1/chat/completions',
                    headers={'Authorization':'Bearer '+key},json=req,timeout=(15,120))
                meta={'started_utc':started,'wall_seconds':time.monotonic()-t,'request_sha256':req_sha,
                      'http_status':response.status_code,'request_id':response.headers.get('x-request-id')}
                if response.status_code!=200:
                    # Do not record headers, credentials, or possibly sensitive error text.
                    save(folder/'metadata.json',meta)
                    save(folder/'result.json',{'status':'http_error','label':None})
                    break
                raw=response.json();save(folder/'response.json',raw)
                meta.update(returned_model=raw.get('model'),response_id=raw.get('id'),usage=raw.get('usage'))
                save(folder/'metadata.json',meta)
                choice=raw.get('choices',[{}])[0]
                save(folder/'result.json',parse_label(choice.get('message',{}).get('content'),row['condition'],choice.get('finish_reason')))
                calls+=1
            except Exception as exc:
                save(folder/'failure.json',{'error_type':type(exc).__name__,'started_utc':started,
                     'wall_seconds':time.monotonic()-t,'status':'uncertain_no_automatic_retry'})
                # Keep inflight: a timeout may have consumed a paid request.
                raise RuntimeError('Request failed; details recorded without secrets. No automatic retry.') from None
        print(json.dumps(summarize(out,rows),ensure_ascii=False))
    finally:
        lock.unlink()


if __name__=='__main__': main()
