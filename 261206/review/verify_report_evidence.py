"""Independent calculation path over saved artifacts; no models or original evaluators run."""
from pathlib import Path
from collections import Counter
from decimal import Decimal,ROUND_HALF_UP
import csv,hashlib,json
BASE=Path(__file__).resolve().parents[1];OUT=BASE/'review'
def read(rel):return json.loads((BASE/rel).read_text())
def lines(rel):return [json.loads(s) for s in (BASE/rel).read_text().splitlines() if s.strip()]
checks=[]
def check(name,actual,expected):
 checks.append({'name':name,'actual':actual,'expected':expected,'passed':actual==expected})
gold=read('ground_truth/quantity_reference_v1.json');refs=gold['records']
check('reference_count',len(refs),9)
for src in gold['source_manifest']:
 check('original_hash_'+src['document_id'],hashlib.sha256((BASE/src['file']).read_bytes()).hexdigest(),src['sha256'])
for r in refs:
 value=sum((Decimal(str(s['stored_value'])) for s in r['contributing_source_values']),Decimal(0))
 check(r['id']+'_rounding',value.quantize(Decimal('1'),rounding=ROUND_HALF_UP),Decimal(r['bill_raw_value']))
# JSON serializer below handles Decimal.
ex=lines('modules/schema_to_json/extracted_cells.jsonl')
check('extracted_cells',len(ex),207)
check('distinct_extracted_cells',len({(x['sheet_id'],x['cell']) for x in ex}),207)
for job in ['d01_s002','d02_s001','d02_s002']:
 raw=lines('modules/schema_to_json/runs/'+job+'/records.jsonl')
 check('run_records_'+job,len(raw),{'d01_s002':9,'d02_s001':37,'d02_s002':161}[job])
items=read('modules/sudowoodo/items.json');mapping={(c['sheet_id'],c['cell']):i['id'] for i in items for c in i['cells']}
relations=[{'id':r['id'],'left':mapping.get(('d01_s002',r['bill_source']['quantity_cell'])),
             'rights':[mapping.get(('d02_s001',s['cell'])) for s in r['contributing_source_values']]} for r in refs]
surviving=[r for r in relations if r['left'] and all(r['rights'])]
check('surviving_relations',len(surviving),7)
check('component_edges',sum(len(r['rights']) for r in relations),17)
check('available_component_edges',sum(bool(r['left'] and x) for r in relations for x in r['rights']),15)
retrieval=[];published=read('reports/retrieval_evaluation.json')
for model in ['distilbert','distilbert_multilingual']:
 for stage in ['pretrained','ssl']:
  candidates=lines(f'modules/sudowoodo/results/{model}/{stage}/candidates.jsonl')
  pub=next(r for r in published['results'] if r['model']==model and r['stage']==stage)
  for k in [1,5,10,20]:
   pairs={(c['left_id'],c['right_id']) for c in candidates if c['rank_for_right']<=k}
   hits=sum(all((r['left'],x) in pairs for x in r['rights']) for r in surviving)
   edges=sum((r['left'],x) in pairs for r in relations for x in r['rights'] if r['left'] and x)
   m=next(m for m in pub['metrics'] if m['k']==k)
   check(f'{model}_{stage}_{k}_relations',hits,m['complete_relations'])
   check(f'{model}_{stage}_{k}_edges',edges,m['quantity_source_edge_hits'])
   retrieval.append({'model':model,'stage':stage,'k':k,'relation_hits':hits,'full_denominator':9,'conditional_denominator':7,
                     'full_rate':hits/9,'conditional_rate':hits/7,'edge_hits':edges,'full_edge_denominator':17,'conditional_edge_denominator':15,
                     'candidate_pairs':len(pairs),'candidate_pair_reduction':1-len(pairs)/117})
known={(r['left'],x) for r in relations for x in r['rights'] if r['left'] and x}
for model in ['distilbert','distilbert_multilingual']:
 scored=lines(f'modules/smutf/results/{model}/scored_pairs.jsonl')
 pub=next(x for x in read('reports/alignment_evaluation.json')['results'] if x['model']==model)
 for field in ['smutf_base_match','smutf_provisional_match','smutf_tag_zeroed_match']:
  pairs={(x['left_id'],x['right_id']) for x in scored if x[field]}
  published_variant=next(x for x in pub['variants'] if x['variant']==field)
  check(model+'_'+field+'_accepted',len(pairs),published_variant['accepted_pairs'])
  check(model+'_'+field+'_known',len(pairs&known),published_variant['accepted_known_positive_pairs'])
  check(model+'_'+field+'_relations',sum(all((r['left'],x) in pairs for x in r['rights']) for r in surviving),published_variant['complete_relations'])
raw=lines('modules/paladin/results/distilbert_pair_results.jsonl');vr=read('reports/verification_evaluation.json')
check('verification_pair_terminals',dict(Counter(x['paladin_status'] for x in raw)),vr['pair_terminal_counts'])
check('verification_pair_count',len(raw),106)
check('all_raw_verification_pairs_held',all(x['paladin_status'].startswith('held_') for x in raw),True)
trace=list(csv.DictReader((BASE/'reports/rq2_item_trace.tsv').open(),delimiter='\t'))
check('trace_count',len(trace),9)
check('trace_outcomes',dict(Counter(x['final_outcome'] for x in trace)),vr['quantity_item_outcomes'])
observations=lines('modules/paladin/results/pair_observations.jsonl')
for f in vr['condition_flags_all_pairs']:
 check('condition_'+f,sum(bool(x[f]) for x in observations),vr['condition_flags_all_pairs'][f]['true'])
report={'status':'passed' if all(c['passed'] for c in checks) else 'discrepancies_found','checks':checks,
 'retrieval_conditional_metrics':retrieval,'independence':'separate recalculation code by same agent; NOT independent human audit',
 'limits':['Stored extraction records checked; semantic field accuracy not established.','No fresh source workbook formula reading.','Shared frozen gold and artifacts; no independent relabeling.','All final predictions unavailable; numeric accuracy N/A.']}
(OUT/'evidence_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str)+'\n')
text=['보고 수치 대조 및 분모 보완',f'결과 {report["status"]}; {sum(c["passed"] for c in checks)}/{len(checks)} 검사 일치.',
 '같은 에이전트가 별도 코드 경로로 저장 원시 출력·정답·평가 파일을 재계산한 감사다. 독립 사람 검증 아님.',
 '원본 파일 hash, 정답 수량 반올림, 셀 반환 수, 후보 순위/구성관계, 대응 수용, 보류 상태, 추적표를 대조.',
 '', '검색: 전체 분모9관계와 입력 생존 조건부 분모7관계를 함께 보고.',
 'Top-20의 7/9는 검색 구분 성능이 아니라 전처리 생존 경로의 전체 포함 결과다.',
 'Top-20 조건부7/7, 구성관계15/15. 후보쌍 감축률0%. Top-1/5의 순위 능력과 구분.','']
for r in retrieval:
 text.append(f'{r["model"]} {r["stage"]} K={r["k"]}: 전체 {r["relation_hits"]}/9, 조건부 {r["relation_hits"]}/7; 후보 {r["candidate_pairs"]}/117, 감축 {r["candidate_pair_reduction"]:.1%}')
text+=['','검증: 기간 조건 불명은 현재 내역서/수량산출서 과업과 응용 코드의 불일치로 해석한다.',
 '최초 보류104/2는 상호 배타적인 순차 경로 빈도이며 모든 원인의 상대 중요도가 아니다.',
 '이번 실험 성격은 탐색적 적용 및 기술적 한계 분석. 모든 모듈 정확도·불일치 탐지 검증 완료가 아니다.']
(OUT/'evidence_audit_summary.txt').write_text('\n'.join(text)+'\n')
print(report['status'],len(checks),'checks; discrepancies:',[c['name'] for c in checks if not c['passed']])
