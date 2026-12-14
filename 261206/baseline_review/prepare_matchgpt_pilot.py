"""Offline preparation only: no API, labels, model installation, or gold reads."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'baseline_review'/'matchgpt_pilot';OUT.mkdir(exist_ok=True)
items_path=ROOT/'modules/smutf/input/items.json'
pairs_path=ROOT/'modules/smutf/input/distilbert/candidates.jsonl'
items={x['id']:x for x in json.loads(items_path.read_text())}
pairs=[json.loads(x) for x in pairs_path.read_text().splitlines() if x.strip()]
assert len(items)==22 and len(pairs)==117
assert len({(x['left_id'],x['right_id']) for x in pairs})==117
prompts={
 'P0_original_task':"Do the two entity descriptions match? Answer with 'Yes' if they do and 'No' if they do not.\nEntity 1: {left}\nEntity 2: {right}",
 'P1_quantity_task':'''두 건설 문서 항목은 수량 검증을 위한 직접 대응 또는 집계 구성 관계의 후보인가?
공종·항목명·규격·단위 문맥을 고려하라. 수치가 같거나 비슷하다는 이유로 판단하지 마라.
집계 구성 관계의 후보라는 판단은 전체 집계식이나 완전한 의미 동등성이 확정됐다는 뜻이 아니다.
장비·규격 동등성은 별도 검토 대상이다. 항목 수량값은 제공되지 않는다.
Yes, No, Unknown 중 하나만 출력하라. 근거가 불충분하면 Unknown을 출력하라.
항목 1: {left}
항목 2: {right}'''
}
records=[]
for pair in pairs:
 a,b=items[pair['left_id']],items[pair['right_id']]
 # Exactly upstream matching features; quantities/coordinates/IDs excluded from model input.
 left=json.dumps(a['features'],ensure_ascii=False,sort_keys=True)
 right=json.dumps(b['features'],ensure_ascii=False,sort_keys=True)
 for condition,template in prompts.items():
  records.append({'pair_id':a['id']+'__'+b['id'],'condition':condition,'left_id':a['id'],'right_id':b['id'],'prompt':template.format(left=left,right=right)})
with (OUT/'requests.jsonl').open('w') as f:
 for r in records:f.write(json.dumps(r,ensure_ascii=False)+'\n')
# Metadata separate from model request; preserves exact upstream source evidence.
(OUT/'source_index.json').write_text(json.dumps([{k:v for k,v in x.items() if k!='text'} for x in items.values()],ensure_ascii=False,indent=2)+'\n')
config={'status':'prepared_offline_not_executed','model_proposal':'gpt-4.1-mini-2025-04-14','temperature':0,'max_output_tokens':32,'conditions':list(prompts),'pairs_per_condition':117,'total_planned_requests':234,'repetitions':1,'few_shot_examples':0,'quantity_values_in_prompt':False,'input_features':'unchanged SMUTF features','group_aggregation':'not_implemented','strict_parser':{'allowed_P0':['Yes','No'],'allowed_P1':['Yes','No','Unknown'],'normalization':'strip whitespace, trailing period, casefold; any other output invalid; no substring matching'},'gold_policy':'evaluation_only_no_gold_read_by_preparation','source_hashes':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [items_path,pairs_path]},'interpretation':'P0 and P1 differ in task and abstention policy; combined adaptation comparison, not a single-factor causal ablation'}
(OUT/'config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2)+'\n')
assert len(records)==234
assert all('value' not in json.loads(r['prompt'].split('Entity 1: ')[1].split('\n')[0]) for r in records if r['condition']=='P0_original_task')
print('Offline verified: 22 unchanged items, 117 unique pairs, 234 prompt records; no API calls.')
