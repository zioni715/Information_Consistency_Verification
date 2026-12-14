"""Offline integration checks. All HTTP calls mocked; only temporary output."""
import importlib.util
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
import requests

path=Path(__file__).with_name('run_matchgpt_pilot.py')
spec=importlib.util.spec_from_file_location('pilot_runner',path)
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
assert r.parse_label(' Yes. ','P0_original_task','stop')['label']=='Yes'
assert r.parse_label('not yes','P0_original_task','stop')['status']=='invalid'
assert r.parse_label('Unknown','P0_original_task','stop')['status']=='invalid'
assert r.parse_label('Unknown','P1_quantity_task','stop')['status']=='abstained'
assert r.parse_label('Yes','P0_original_task','length')['status']=='truncated'
cfg,rows,identity=r.load_inputs();rows=rows[:2]
class Response:
 status_code=200
 headers={'x-request-id':'mock-request'}
 def json(self):
  return {'id':'mock','model':'mock-model','usage':{'total_tokens':3},'choices':[{'message':{'content':'Yes'},'finish_reason':'stop'}]}
with tempfile.TemporaryDirectory(prefix='matchgpt-check-') as tmp:
 with patch.object(r,'PILOT',Path(tmp)),patch.object(r,'load_inputs',return_value=(cfg,rows,identity)),patch('sys.argv',['runner','--execute','--limit','1']),patch.dict('os.environ',{'OPENAI_API_KEY':'offline-placeholder'}),patch('requests.post',return_value=Response()) as http:
  r.main();assert http.call_count==1
  r.main();assert http.call_count==2 # first success skipped, next request called
  r.main();assert http.call_count==2 # all complete, zero extra calls
  result=json.loads((Path(tmp)/'run_v1/summary.json').read_text());assert result['recorded_usage']['total_tokens']==6
with tempfile.TemporaryDirectory(prefix='matchgpt-timeout-check-') as tmp:
 with patch.object(r,'PILOT',Path(tmp)),patch.object(r,'load_inputs',return_value=(cfg,rows,identity)),patch('sys.argv',['runner','--execute']),patch.dict('os.environ',{'OPENAI_API_KEY':'offline-placeholder'}),patch('requests.post',side_effect=requests.Timeout()) as http:
  for _ in range(2):
   try:r.main()
   except RuntimeError:pass
   else:raise AssertionError('Timeout or uncertain request must stop')
  assert http.call_count==1
report={'status':'passed','network_calls':0,'checks':['strict_label_parser','truncation_not_scored','resume_skips_saved_response','limit_counts_only_new_calls','usage_summary','timeout_preserves_uncertain_request','uncertain_resume_blocks_resubmission'],'temporary_outputs_removed':True}
r.save(path.with_name('runner_check_results.json'),report)
print(json.dumps(report))
