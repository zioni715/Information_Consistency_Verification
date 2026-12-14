"""Freeze upstream inputs and define auditable civil-earthwork scope."""
import json, shutil, hashlib, re, collections
from pathlib import Path
P=Path(__file__).resolve().parent; ROOT=P.parent.parent

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2))
def writejsonl(p,rows):
 with p.open('w') as f:
  for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
def operations(s):
 s=re.sub(r'\s+','',s)
 return [op for op,words in {'excavation':['터파기','굴착','절토','흙깎기'],'backfill':['되메우기','되메움'],'fill':['성토','흙쌓기'],'surplus':['잔토','사토','토사반출'],'compaction':['다짐']}.items() if any(w in s for w in words) and not (op=='compaction' and '비다짐' in s)]
def scope(x):
 f=x['features'];name=f.get('item_name','');cat=f.get('work_category','');sheet=x['source_sheet']
 if '건축' in name or cat=='건축':return 'excluded','explicit_building_work',[]
 if '천공홀' in name or 'H-PILE' in name:return 'review','temporary_pile_hole_backfill_boundary',[]
 ops=operations(name)
 if ops:return 'included','explicit_earthwork_operation',ops
 if sheet in ('토공집계표','토공수량집계표'):
  ops=operations(cat+' '+ ' '.join(c.get('cost_component','') for c in x['cells']))
  if ops:return 'included','earthwork_components_in_earthwork_summary',ops
  return 'review','earthwork_sheet_but_operation_unresolved',[]
 if '토공' in cat or '토공' in sheet:return 'review','earthwork_context_only_not_sufficient',[]
 return 'excluded','not_civil_earthwork',[]
if __name__=='__main__':
 manifest=[]
 def copy(src,rel):
  dst=P/'input'/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
  assert sha(src)==sha(dst);manifest.append({'original':str(src.relative_to(ROOT)),'copy':str(dst.relative_to(P)),'sha256':sha(dst)})
 copy(ROOT/'SMUTF/test1/input/items.json','items.json')
 for model in ['distilbert','distilbert_multilingual']:
  copy(ROOT/'SMUTF/test1/results'/model/'provisional_matches.jsonl',model+'/provisional_matches.jsonl')
 copy(ROOT/'SMUTF/test1/results/summary.json','smutf_summary.json')
 items=json.loads((P/'input/items.json').read_text());audit=[];included=[]
 for x in items:
  decision,reason,ops=scope(x)
  audit.append(dict(item_id=x['id'],decision=decision,reason=reason,operations=ops,features=x['features'],source_file=x['source_file'],source_sheet=x['source_sheet'],source_row=x['source_row']))
  if decision=='included':included.append(x)
 ids={x['id'] for x in included};pair_stats={};participating=set()
 for model in ['distilbert','distilbert_multilingual']:
  pairs=[json.loads(s) for s in (P/'input'/model/'provisional_matches.jsonl').read_text().splitlines()]
  selected=[r for r in pairs if r['left_id'] in ids and r['right_id'] in ids]
  writejsonl(P/'input'/model/'earthwork_pairs.jsonl',selected)
  pair_stats[model]={'upstream_provisional_pairs':len(pairs),'both_sides_earthwork_pairs':len(selected)}
  participating.update(i for r in selected for i in [r['left_id'],r['right_id']])
 # Copy prepared snapshots of entire represented documents only as read-only evidence
 # and formula dependency values; never add their unextracted cells as item records.
 docids={x['document_id'] for x in included}
 for doc in sorted(docids):
  for src in sorted((ROOT/'schema-to-json/test1/prepared').glob(doc+'_s*.json')):copy(src,'prepared/'+src.name)
 writejsonl(P/'scope_audit.jsonl',audit);dump(P/'input/earthwork_items.json',included)
 dump(P/'input_manifest.json',manifest)
 dump(P/'scope_summary.json',{'decisions':dict(collections.Counter(x['decision'] for x in audit)),'included_reasons':dict(collections.Counter(x['reason'] for x in audit if x['decision']=='included')),'pairs':pair_stats,'participating_items':len(participating),'scope':'Civil engineering earthwork only; explicit building work excluded; ambiguous scope held for review.'})
 dump(P/'run_status.json',{'stage':'inputs_prepared','complete':False})
 print((P/'scope_summary.json').read_text())
