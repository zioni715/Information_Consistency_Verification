"""Civil-earthwork PALADIN validation; results stay conditional on upstream alignment."""
import json,sqlite3,re,collections,time,unicodedata
from pathlib import Path
from decimal import Decimal
from formula_subset import number,near,evaluate
from prepare_experiment import dump,writejsonl,operations
from sqlite_runner import run,gate,leaf
P=Path(__file__).resolve().parent

def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',str(s))).lower()
def known(s):return norm(s) not in ('','xx','nan','none','-','--')
def unit(s):
 s=norm(s).replace('^','')
 return {'m³':'m3','㎥':'m3','m²':'m2','㎡':'m2','원':'krw','₩':'krw'}.get(s,s)
def pair_record(p,items,audit):
 a,b=items[p['left_id']],items[p['right_id']];aid,bid=a['id'],b['id'];issues=[];observations=[]
 def fields(x):
  out=collections.defaultdict(list)
  for c in x['cells']:
   try:v=number(c['value'])
   except ValueError:issues.append({'item':x['id'],'cell':c['cell'],'reason':'non_numeric'});continue
   u=unit(c.get('unit',''));t=c['type'];comp=norm(c.get('cost_component',''));period=norm(c.get('period',''))
   # Money roles with physical units are not silently reclassified.
   if t in ('Amount','UnitPrice') and u!='krw':
    issues.append({'item':x['id'],'cell':c['cell'],'reason':'money_role_without_currency_unit'});continue
   if t not in ('Quantity','UnitPrice','Amount') or not known(u) or not known(comp):continue
   out[(t,u,comp,period)].append((c,v))
  return out
 fa,fb=fields(a),fields(b)
 common=set(fa)&set(fb)
 for key in sorted(common):
  if len(fa[key])!=1 or len(fb[key])!=1:
   issues.append({'reason':'ambiguous_repeated_numeric_role','key':key});continue
  (ca,va),(cb,vb)=fa[key][0],fb[key][0]
  observations.append({'role':key,'left_cell':ca['cell'],'right_cell':cb['cell'],'left_value':str(va),'right_value':str(vb),'difference':str(va-vb),'equal_with_tolerance':near(va,vb),'period_known':known(key[3])})
 same_project=a['document_group']==b['document_group']
 op_overlap=bool(set(audit[aid]['operations'])&set(audit[bid]['operations']))
 # A conservative metadata screen, not proof of identical physical coverage.
 af,bf=a['features'],b['features'];same_name=norm(af['item_name'])==norm(bf['item_name'])
 same_spec=known(af['specification']) and known(bf['specification']) and norm(af['specification'])==norm(bf['specification'])
 same_context=known(af['work_category']) and norm(af['work_category'])==norm(bf['work_category'])
 metadata=int(same_name and same_spec and same_context)
 periods=int(bool(observations) and all(o['period_known'] for o in observations))
 return dict(id=aid+'__'+bid,left_id=aid,right_id=bid,same_project=int(same_project),operation_overlap=int(op_overlap),has_comparison=int(bool(observations)),metadata_compatible=metadata,period_known=periods,numeric_equal=int(bool(observations) and all(o['equal_with_tolerance'] for o in observations)),observations=observations,issues=issues,upstream_issues_present=bool(a['upstream_issues'] or b['upstream_issues']),alignment_confirmed=False)

def trees():
 pair=gate('same_project','pairs','same_project=1',
  gate('compatible_earthwork_operation','pairs','operation_overlap=1',
   gate('unambiguous_numeric_roles_and_units','pairs','has_comparison=1',
    gate('matching_name_specification_context','pairs','metadata_compatible=1',
     gate('known_same_period','pairs','period_known=1',
      gate('conditional_numeric_agreement','pairs','numeric_equal=1',leaf('conditional_equal_not_confirmed'),leaf('conditional_difference_review')),
      leaf('held_period_unknown')),
     leaf('held_alignment_or_coverage_unknown')),
    leaf('held_numeric_role_unit_or_multiplicity')),
   leaf('held_different_earthwork_operation')),
  leaf('held_different_project'))
 formula=gate('extracted_cell_agrees_with_snapshot','formulae','source_match=1',
  gate('explicit_source_formula_exists','formulae','has_formula=1',
   gate('supported_formula_and_dependencies','formulae','evaluable=1',
    gate('cached_value_matches_formula','formulae','decimal_near(actual,expected)=1',leaf('cached_formula_consistent'),leaf('cached_formula_difference_review')),
    leaf('formula_unsupported_or_dependency_missing')),
   leaf('no_explicit_formula')),
  leaf('extraction_snapshot_difference'))
 return {'pairs':pair,'formulae':formula}
if __name__=='__main__':
 t0=time.time();out=P/'results';out.mkdir(exist_ok=True)
 dump(P/'run_status.json',{'stage':'building_constraints','complete':False})
 items={x['id']:x for x in json.loads((P/'input/earthwork_items.json').read_text())};audit={x['item_id']:x for x in [json.loads(s) for s in (P/'scope_audit.jsonl').read_text().splitlines()]}
 sets={m:[json.loads(s) for s in (P/'input'/m/'earthwork_pairs.jsonl').read_text().splitlines()] for m in ['distilbert','distilbert_multilingual']}
 unique={p['left_id']+'__'+p['right_id']:p for ps in sets.values() for p in ps};records={k:pair_record(v,items,audit) for k,v in sorted(unique.items())}
 writejsonl(out/'pair_observations.jsonl',records.values())
 participating={x for p in unique.values() for x in [p['left_id'],p['right_id']]}
 snapshots={};lookup={}
 for path in sorted((P/'input/prepared').glob('*.json')):
  sh=json.loads(path.read_text());snapshots[sh['id']]=sh
  for row in sh['rows']:
   for c in row['cells']:lookup[(sh['document_id'],sh['sheet'],c['cell'])]=c
 formulae=[]
 for iid in sorted(participating):
  x=items[iid]
  for c in x['cells']:
   # Component summary rows: only physical-volume cells are earthwork targets.
   if audit[iid]['reason']=='earthwork_components_in_earthwork_summary' and unit(c.get('unit','')) not in ('m3','m3/m'):continue
   rid=iid+'__'+c['cell'];src=lookup.get((x['document_id'],x['source_sheet'],c['cell']));raw_formula=src.get('formula') if src else None
   r={'id':rid,'item_id':iid,'source_file':x['source_file'],'source_sheet':x['source_sheet'],'cell':c['cell'],'upstream_type':c['type'],'upstream_unit':c.get('unit'),'actual':None,'expected':None,'source_match':0,'has_formula':int(bool(raw_formula)),'evaluable':0,'formula':raw_formula,'dependencies':[],'reason':None}
   try:
    actual=number(c['value']);r['actual']=str(actual)
    r['source_match']=int(src is not None and near(actual,number(src['value'])))
    if raw_formula:
     expected,deps=evaluate(raw_formula,lookup,x['document_id'],x['source_sheet']);r.update(expected=str(expected),evaluable=1,dependencies=deps,difference=str(actual-expected))
    elif src and src.get('formula_attributes'):r['reason']='shared_formula_body_unavailable'
    else:r['reason']='no_explicit_formula_in_snapshot'
   except Exception as e:
    # Unsupported syntax/data is an explicit hold, never a passing zero.
    r['reason']=type(e).__name__+': '+str(e)
   formulae.append(r)
 writejsonl(out/'formula_observations.jsonl',formulae)
 dbpath=P/'validation.sqlite';db=sqlite3.connect(dbpath)
 db.executescript('DROP TABLE IF EXISTS pairs; DROP TABLE IF EXISTS formulae; CREATE TABLE pairs(id TEXT PRIMARY KEY,same_project INTEGER,operation_overlap INTEGER,has_comparison INTEGER,metadata_compatible INTEGER,period_known INTEGER,numeric_equal INTEGER); CREATE TABLE formulae(id TEXT PRIMARY KEY,source_match INTEGER,has_formula INTEGER,evaluable INTEGER,actual TEXT,expected TEXT);')
 for r in records.values():db.execute('INSERT INTO pairs VALUES (?,?,?,?,?,?,?)',tuple(r[k] for k in ['id','same_project','operation_overlap','has_comparison','metadata_compatible','period_known','numeric_equal']))
 for r in formulae:db.execute('INSERT INTO formulae VALUES (?,?,?,?,?,?)',tuple(r[k] for k in ['id','source_match','has_formula','evaluable','actual','expected']))
 db.commit();db.close()
 alltrees=trees();dump(P/'validation_trees.json',alltrees)
 summaries={};terminals={}
 for table,tree in alltrees.items():
  outputs={strategy:run(dbpath,tree,'SELECT id FROM '+table,strategy) for strategy in ['BFS','DFS']}
  for strategy,result in outputs.items():dump(out/(table+'_'+strategy+'.json'),result)
  a={r['node']:(r['population'],r['valid'],r['invalid']) for r in outputs['BFS']['nodes']};b={r['node']:(r['population'],r['valid'],r['invalid']) for r in outputs['DFS']['nodes']};assert a==b
  leafnames=set()
  def leaves(t):
   if t['left'] is None and t['right'] is None:leafnames.add(t['name'])
   for c in ['left','right']:
    if t[c]:leaves(t[c])
  leaves(tree);terminal={i:r['node'] for r in outputs['BFS']['nodes'] if r['node'] in leafnames for i in r['population']}
  expected=set(records) if table=='pairs' else {r['id'] for r in formulae};assert set(terminal)==expected
  terminals[table]=terminal;summaries[table]={'population':len(expected),'terminal_counts':dict(collections.Counter(terminal.values())),'bfs_dfs_identical':True,'seconds':{k:v['seconds'] for k,v in outputs.items()}}
 for m,ps in sets.items():
  rows=[dict(p,paladin_pair_id=p['left_id']+'__'+p['right_id'],paladin_status=terminals['pairs'][p['left_id']+'__'+p['right_id']],confirmed_document_error=False) for p in ps]
  writejsonl(out/(m+'_pair_results.jsonl'),rows)
  summaries[m]={'pairs':len(rows),'terminal_counts':dict(collections.Counter(x['paladin_status'] for x in rows))}
 for r in formulae:r['paladin_status']=terminals['formulae'][r['id']]
 writejsonl(out/'formula_results.jsonl',formulae)
 summaries.update(participating_items=len(participating),confirmed_document_errors=0,scope=json.loads((P/'scope_summary.json').read_text()),elapsed_seconds=time.time()-t0,interpretation='Pair differences remain conditional on alignment, units, period and coverage. Formula validation compares upstream cached values, not recalculated workbooks.')
 dump(out/'summary.json',summaries);dump(P/'run_status.json',{'stage':'validation_completed','complete':True,'next':'review_and_verification'})
 print(json.dumps(summaries,ensure_ascii=False,indent=2))
