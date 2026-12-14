"""Read-only prediction evaluation against reviewed quantity cell paths."""
import json
from pathlib import Path
from collections import Counter
BASE=Path(__file__).resolve().parents[1];OUT=BASE/'baseline_review/relation_v2'
refs=json.loads((BASE/'reports/retrieval_evaluation.json').read_text())['results'][0]['metrics'][0]['items']
items=json.loads((BASE/'baseline_review/representation_review/cell_items_proposal.json').read_text())
byold={}
for i in items:byold.setdefault(i['old_item_id'],[]).append(i)
records=[];counts=Counter();usage=Counter();models=Counter();ids=[]
for f in (OUT/'run_v1').glob('*/*/result.json'):
 r=json.loads(f.read_text());records.append({'pair_id':f.parent.name,**r});counts[r.get('label') or r['status']]+=1
 raw=f.with_name('response.json')
 if raw.exists():
  a=json.loads(raw.read_text());ids.append(a['id']);models[a['model']]+=1
  for k,v in a.get('usage',{}).items():
   if type(v)==int:usage[k]+=v
pred={x['pair_id']:x for x in records};traces=[]
for r in refs:
 left=byold[r['left_id']][0]['id'];expected='aggregate_component' if len(r['required_source_cells'])>1 else 'direct'
 edges=[]
 for cell in r['required_source_cells']:
  right=next((i['id'] for i in items if i['sheet']=='전체토공집계표' and i['cell']==cell),None)
  obj=pred.get(left+'__'+right,{}) if right else {}
  edges.append({'cell':cell,'right_id':right,'predicted':obj.get('label'),'expected':expected,
                'quantity_relation_accepted':obj.get('label') in ['direct','aggregate_component'],
                'typed_label_correct':obj.get('label')==expected})
 traces.append({'id':r['id'],'edges':edges,'relation_accepted':all(e['quantity_relation_accepted'] for e in edges),
                'typed_relation_correct':all(e['typed_label_correct'] for e in edges)})
knownpairids={byold[r['left_id']][0]['id']+'__'+i['id'] for r in refs for cell in r['required_source_cells'] for i in items if i['sheet']=='전체토공집계표' and i['cell']==cell}
accepted=[x for x in records if x.get('label') in ['direct','aggregate_component']]
report={'status':'completed' if len(records)==171 else 'partial','completed':len(records),'planned':171,'label_counts':dict(counts),
 'usage':dict(usage),'models':dict(models),'unique_response_ids':len(set(ids)),
 'reference_edges':17,'available_reference_edges':len(knownpairids),
 'known_edges_accepted':sum(e['quantity_relation_accepted'] for t in traces for e in t['edges']),
 'known_edges_typed_correct':sum(e['typed_label_correct'] for t in traces for e in t['edges']),
 'relations_accepted':sum(t['relation_accepted'] for t in traces),
 'relations_typed_correct':sum(t['typed_relation_correct'] for t in traces),
 'reference_relations':9,'accepted_unreviewed_pairs':[r for r in accepted if r['pair_id'] not in knownpairids],
 'relations':traces,'precision':None,'macro_f1':None,
 'limits':['No term normalization rule added.','V2 changes input units, source context, labels and output schema together; not a single-factor ablation.','No independent full 171-pair negative gold.','No aggregate formula generation or final numeric decision.']}
review_path=OUT/'user_reviewed_negative.json'
if review_path.exists():
 review=json.loads(review_path.read_text())
 report['user_reviewed_negative']=review
 report['reviewed_negative_predicted_positive']=int(review['prediction'] in ['direct','aggregate_component'])
 report['accepted_unreviewed_pairs']=[r for r in report['accepted_unreviewed_pairs'] if r['pair_id']!=review['pair_id']]
(OUT/'evaluation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
(OUT/'accepted_unreviewed_pairs.json').write_text(json.dumps(report['accepted_unreviewed_pairs'],ensure_ascii=False,indent=2)+'\n')
lines=['原文 문맥 기반 4라벨 실행 결과 (용어 규칙 미추가)'.replace('原文','원문'),f'상태 {report["status"]}; 완료 {len(records)}/171',f'라벨 분포 {dict(counts)}',f'알려진 구성 관계 수용 {report["known_edges_accepted"]}/17; 유형까지 일치 {report["known_edges_typed_correct"]}/17.',f'전체 관계 수용 {report["relations_accepted"]}/9; 유형까지 일치 {report["relations_typed_correct"]}/9.',f'입력에 남은 정답 구성 셀 관계 {len(knownpairids)}/17. 상위 누락 2건은 분모 유지.',f'수용했으나 미검토인 쌍 {len(report["accepted_unreviewed_pairs"])}개. 자동 오탐 처리하지 않음.',f'실사용 토큰 {dict(usage)}', '전체 Precision/macro-F1 N/A. 원문 근거의 정확성은 구조 검사와 별도로 검토 필요.', '직접/집계 구성은 수량 관계 후보다. 집계식 완성이나 수치 판정 성공을 뜻하지 않는다.', '기존 GT 유지. 용어 정규화는 미래 별도 조건. V1과 입력·과업이 함께 달라 성능 차이를 한 요인에 귀속하지 않는다.']
(OUT/'result_summary.txt').write_text('\n'.join(lines)+'\n')
print(json.dumps({k:report[k] for k in ['status','completed','label_counts','known_edges_accepted','known_edges_typed_correct','relations_accepted','relations_typed_correct']},ensure_ascii=False))

if review_path.exists():
 with (OUT/'result_summary.txt').open('a') as f:
  f.write('\n사용자 검토: D28↔G4는 비대응. 근거는 0 수량이 아닌 공종 계층·집계 범위 차이. 모델 direct는 오수용.\nG4가 모든 터파기와 의미적으로 무관하다는 뜻은 아니다. 전체 Precision/F1은 미검토 쌍 때문에 N/A.\n')
