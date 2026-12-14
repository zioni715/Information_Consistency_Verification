"""Original XLS file Astra Max Responses request, streaming evidence, no automatic retry."""
import argparse,base64,hashlib,json,os,sys,time
from datetime import datetime,timezone
from pathlib import Path
BASE=Path(__file__).resolve().parents[1];P=BASE/'commercial_comparison';OUT=P/'results/original_files/astra_max_v1'
def save(path,obj):
 path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(path)
def now():return datetime.now(timezone.utc).isoformat()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--execute',action='store_true');a=parser.parse_args()
 cfg=json.loads((P/'astra_comparison_config.json').read_text());data=(P/'inputs/target_locations.json').read_text();prompt=(P/cfg['instructions']).read_text()
 reference=json.loads((BASE/'ground_truth/quantity_reference_v1.json').read_text())
 content=[{'type':'input_text','text':'Return a JSON object as instructed. Target locations and document ids follow:\n'+data}]
 file_manifest=[]
 for src in reference['source_manifest']:
  file=BASE/src['file'];blob=file.read_bytes()
  assert hashlib.sha256(blob).hexdigest()==src['sha256']
  content.append({'type':'input_file','filename':file.name,'file_data':'data:application/vnd.ms-excel;base64,'+base64.b64encode(blob).decode()})
  file_manifest.append({'file':src['file'],'sha256':src['sha256'],'bytes':len(blob)})
 body={'model':cfg['model'],'reasoning':cfg['reasoning'],'instructions':prompt,'input':[{'role':'user','content':content}],'max_output_tokens':cfg['max_output_tokens'],
       'text':{'format':{'type':'json_object'}},'tools':[],'stream':True,'store':False}
 encoded=json.dumps(body,ensure_ascii=False).encode();sha=hashlib.sha256(encoded).hexdigest()
 if not a.execute:
  save(P/'astra_original_files_dry_run.json',{'status':'prepared_no_api','request_sha256':sha,'target_text_bytes':len(data.encode()),'original_files':file_manifest,'model':cfg['model'],'reasoning':cfg['reasoning']});print('Astra request prepared, no API.');return
 if Path(sys.prefix).resolve()!=(BASE/'environments/s2j').resolve():raise RuntimeError('Use dedicated s2j launcher')
 import requests
 from dotenv import load_dotenv
 load_dotenv(BASE.parent/'.env');key=os.environ.get('OPENAI_API_KEY')
 if not key:raise RuntimeError('OPENAI_API_KEY missing')
 OUT.mkdir(parents=True,exist_ok=True)
 if (OUT/'metrics.json').exists():raise RuntimeError('Existing attempt preserved; no silent retry or overwrite')
 save(OUT/'request.json',body)
 meta={'status':'running','started_utc':now(),'request_sha256':sha,'model_requested':cfg['model'],'reasoning_requested':cfg['reasoning'],
       'max_output_tokens':cfg['max_output_tokens'],'python':sys.executable,'automatic_retries':0,'tools_requested':[],'original_files':file_manifest,'input_condition':'original_XLS_files_direct_base64','provider_processing':'spreadsheet augmentation; up to first 1000 rows/sheet per official docs'}
 save(OUT/'metrics.json',meta);start=time.perf_counter();terminal=None;first_text=None
 try:
  with requests.post('https://api.openai.com/v1/responses',headers={'Authorization':'Bearer '+key},json=body,stream=True,timeout=(15,90)) as response:
   meta['http_status']=response.status_code;meta['request_id']=response.headers.get('x-request-id')
   if response.status_code!=200:raise RuntimeError('HTTP '+str(response.status_code))
   with (OUT/'events.jsonl').open('w') as events:
    for line in response.iter_lines(chunk_size=1):
     if not line.startswith(b'data:'):continue
     chunk=line[5:].strip()
     if chunk==b'[DONE]':break
     event=json.loads(chunk);elapsed=time.perf_counter()-start
     events.write(json.dumps({'elapsed_seconds':elapsed,'event':event},ensure_ascii=False)+'\n');events.flush()
     if event.get('type')=='response.output_text.delta' and first_text is None:first_text=elapsed
     if event.get('type') in ['response.completed','response.incomplete','response.failed']:
      terminal=event['response'];break
     if event.get('type')=='error':raise RuntimeError('API stream error')
  if terminal is None:raise RuntimeError('No terminal event; uncertain request, do not resubmit automatically')
  save(OUT/'response.json',terminal)
  text=''.join(c.get('text','') for x in terminal.get('output',[]) if x.get('type')=='message' for c in x.get('content',[]) if c.get('type')=='output_text')
  (OUT/'output.txt').write_text(text)
  meta.update(status=terminal.get('status'),finished_utc=now(),wall_seconds=time.perf_counter()-start,first_output_seconds=first_text,
              returned_model=terminal.get('model'),returned_reasoning=terminal.get('reasoning'),response_id=terminal.get('id'),
              usage=terminal.get('usage'),incomplete_details=terminal.get('incomplete_details'))
  save(OUT/'metrics.json',meta)
  if terminal.get('status')=='completed':
   obj=json.loads(text);save(OUT/'output.json',obj)
  print(json.dumps(meta,ensure_ascii=False),flush=True)
 except Exception as exc:
  meta.update(status='client_or_api_error_uncertain_no_retry',error_type=type(exc).__name__,wall_seconds=time.perf_counter()-start,finished_utc=now())
  save(OUT/'metrics.json',meta);print(json.dumps(meta,ensure_ascii=False),flush=True);raise SystemExit(1)
if __name__=='__main__':main()
