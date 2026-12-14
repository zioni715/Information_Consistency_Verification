"""Post-run known-positive diagnostics; never turn unreviewed pairs into negatives."""
from collections import Counter
import json
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
P=BASE/'baseline_review/matchgpt_pilot'
config=json.loads((P/'config.json').read_text())
requests=[json.loads(s) for s in (P/'requests.jsonl').read_text().splitlines()]
ref=json.loads((BASE/'reports/alignment_evaluation.json').read_text())['results'][0]['variants'][0]['relations']
known={(r['left'],rid) for r in ref for rid in r['rights'] if rid}
assert len(known)==15
results=[]
for condition in config['conditions']:
 selected=[x for x in requests if x['condition']==condition]
 labels={};counts=Counter();accepted=set();usage=Counter();seconds=0
 for x in selected:
  folder=P/'run_v1'/condition/x['pair_id']
  if not (folder/'result.json').exists():counts['pending']+=1;continue
  obj=json.loads((folder/'result.json').read_text());counts[obj['status']]+=1
  labels[(x['left_id'],x['right_id'])]=obj.get('label')
  if obj.get('label')=='Yes':accepted.add((x['left_id'],x['right_id']))
  if (folder/'metadata.json').exists():
   m=json.loads((folder/'metadata.json').read_text());seconds+=m.get('wall_seconds',0)
   for k,v in (m.get('usage') or {}).items():
    if isinstance(v,int):usage[k]+=v
 traces=[]
 for r in ref:
  edge_labels=[labels.get((r['left'],rid)) if rid else None for rid in r['rights']]
  traces.append({'id':r['id'],'edge_labels':edge_labels,'all_required_edges_yes':bool(edge_labels) and all(x=='Yes' for x in edge_labels)})
 results.append({'condition':condition,'counts':dict(counts),'yes_pairs':len(accepted),'known_positive_pairs_yes':len(known&accepted),'available_known_positive_pairs':15,'reference_component_edges':17,'complete_relations_yes':sum(t['all_required_edges_yes'] for t in traces),'reference_relations':9,'yes_unreviewed_pairs':len(accepted-known),'usage':dict(usage),'sum_request_wall_seconds':seconds,'relations':traces,'precision':None,'f1':None})
complete=all(sum(r['counts'].values())==117 and not r['counts'].get('pending') for r in results)
report={'status':'completed' if complete else 'partial','results':results,'limitations':['P0 targets entity equivalence, not quantity correspondence; positive acceptance is a diagnostic, not P0 task accuracy.','P1 changes task and abstention policy together.','Quantity values omitted; mixed upstream groups preserved.','Unreviewed pairs are not negative gold; Precision/F1 unavailable.','No numerical verification or aggregate operation generation performed.']}
(P/'evaluation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
lines=['MatchGPT 항목 대응 파일럿 결과',f'실행 상태: {report["status"]}','동일 22항목·117쌍, 각 조건 zero-shot 1회. 기존 수량값·정답은 모델 입력에서 제외.','']
for r in results:
 lines += [r['condition'],f'출력 상태: {r["counts"]}',f'Yes {r["yes_pairs"]}/117; 알려진 구성 관계 Yes {r["known_positive_pairs_yes"]}/17 (입력에 존재하는 정답 구성쌍 15개).',f'필요 구성쌍 전체 Yes인 수량 관계 {r["complete_relations_yes"]}/9.',f'Yes 중 미검토 {r["yes_unreviewed_pairs"]}쌍; Precision/F1 N/A.',f'사용 토큰 {dict(r["usage"])}; 요청 구간 시간 합 {r["sum_request_wall_seconds"]:.2f}초.','']
lines+=['기존 SMUTF 태그 조건: 106/117 수용, 알려진 구성 관계 15/17, 전체 관계 7/9.','P0는 원래 동일 엔터티 과업이므로 수량 정답에 대한 Yes 감소를 오판으로 단정하지 않는다.','P1은 수량 대응용 과업 적응과 Unknown 허용을 함께 변경했다. 단일 요인 ablation이 아니다.','두 조건 모두 기존 혼합 항목·2관계 누락을 고치지 않았다. 집계식/최종 수치 판정을 생성한 실험이 아니다.','검토되지 않은 후보를 음성 정답으로 처리하지 않았으며 한국어 건설 문서 일반 성능을 주장하지 않는다.']
(P/'result_summary.txt').write_text('\n'.join(lines)+'\n')
print(json.dumps({'status':report['status'],'results':[{k:r[k] for k in ['condition','counts','yes_pairs','known_positive_pairs_yes','complete_relations_yes']} for r in results]},ensure_ascii=False))
