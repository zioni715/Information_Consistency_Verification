"""Build descriptive RQ reports from existing results; never rerun models."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / 'reports'
v = json.loads((REPORT / 'verification_evaluation.json').read_text())
assert len(v['quantity_items']) == 9
assert v['quantity_item_outcomes'] == {'deferred_before_numerical_decision': 7, 'not_reached_upstream': 2}
assert sum(v['pair_terminal_counts'].values()) == 106
assert v['quantity_decision_coverage']['numerator'] == 0
names = {23:'흙쌓기(노상)',24:'흙쌓기(노체)',26:'땅깎기(토사)',28:'구조물터파기',29:'건축물터파기',31:'구조물 되메우기',32:'건축물 되메우기',34:'사토(토사)',35:'순성토(토사)'}
rows=[]
for item in v['quantity_items']:
    row=int(item['id'].rsplit('r',1)[1])
    missing=item['outcome']=='not_reached_upstream'
    rows.append({
        'item_id':item['id'], 'bill_cell':f'D{row}', 'item_name':names[row],
        'quantity_reference':item['reference_quantity_label'],
        'required_relation_available':not missing,
        'first_observed_block': 'extraction_preprocessing_source_excluded' if missing else 'verification_constraint_not_satisfied',
        'verification_pair_statuses': '|'.join(sorted(set(x for x in item['pair_statuses'] if x))),
        'final_outcome':item['outcome'], 'predicted_quantity_label':item['predicted_quantity_label'],
        'evidence':'reports/verification_evaluation.json; reports/preprocessing_coverage.json',
        'causal_effect':'not_estimated_no_stage_oracle_intervention',
    })
with (REPORT/'rq2_item_trace.tsv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter='\t');w.writeheader();w.writerows(rows)
(REPORT/'rq_results.json').write_text(json.dumps({
    'scope':'single_project_original_normal_quantity_relations',
    'primary_denominator':9,
    'rq1':{'extraction_returned_cells':207,'extraction_target_cells':207,'relation_candidate_coverage_top20':{'numerator':7,'denominator':9},'known_component_edges_accepted':{'numerator':15,'denominator':17},'alignment_unreviewed_accepted_pairs':91,'final_decision_coverage':v['quantity_decision_coverage'],'answered_accuracy':None,'anomaly_detection_recall':None},
    'rq2':{'primary_item_outcomes':v['quantity_item_outcomes'],'candidate_pair_first_terminal_counts':v['pair_terminal_counts'],'item_trace':rows,'stage_improvement_effect':'not_estimated'},
    'evidence_files':['reports/extraction_summary.txt','reports/retrieval_evaluation.json','reports/alignment_evaluation.json','reports/verification_evaluation.json','reports/explanation_summary.txt'],
},ensure_ascii=False,indent=2)+'\n')
(REPORT/'rq1_rq2_report.txt').write_text('''1차 실험 RQ1·RQ2 통합 결과

핵심 결론
초기 5단계 연결은 실행했지만, 고정한 9개 수량 관계의 최종 수치 판정에는 도달하지 못했다.
현재 자료로 확인되는 한계는 추출·전처리의 관계 손실과 검증 입력·제약조건의 불일치다.
특정 모델의 개선 효과나 가장 영향력 있는 단계의 인과적 순위는 아직 입증하지 않았다.

1. 실험 목적과 범위
동일 공사의 내역서와 토공 수량산출서 2파일, 입력 3시트, 수량 관계 9건을 평가한다.
실제 기성 청구의 당회·전회·누계 검증으로 일반화하지 않는다.
원시값을 보존하고 집계 후 정수 반올림한다. 이는 실험 비교 규칙이며 공식 공사 기준이 아니다.
9건은 모두 이 비교 규칙상 정상이다. 규격·장비 동등성은 확정하지 않았다.

2. RQ1: End-to-End 및 단계별 수행 성능
단계 | 평가 단위 | 결과 | 해석
추출 | 대상 셀 | 207/207 반환 | 반환 완전성; 의미 정확도 아님
검색 | 전체 수량 관계 | Top-20 7/9 (77.8%) | 집계는 필요한 구성 셀 전체 포함 조건
대응 | 알려진 구성 관계 | 15/17 (88.2%) | 정답 수량 관계 수용률; 전체 매칭 Recall과 구분
대응 | 전체 수량 관계 | 7/9 (77.8%) | 집계 연산을 생성·검증했다는 뜻 아님
대응 | 후보쌍 | 106/117 수용 | 이 중 91쌍 미검토; Precision/F1 N/A
수치 검증 | 주 평가 항목 | 판정 0/9, 보류 7/9, 미도달 2/9 | 판정 도달률 0%; 답변 정확도 N/A
오류 설명 | 설명 출력 | 9건 생성 | 구조 검사·에이전트 검토만 수행; 독립 품질 점수 N/A

검색 비교: 영어 pretrained/SSL Top-5는 4/9→3/9, 다국어는 6/9→6/9.
Top-1은 영어 1/9→1/9, 다국어 2/9→1/9. 학습 효과의 일관된 개선은 관측되지 않았다.
Top-20은 질의당 내역서 후보 9개를 모두 포함한다. 후보 감축 효과는 없다.
두 검색 모델의 Top-20 쌍이 같으므로 후속 106쌍 결과를 독립 반복 실험으로 세지 않는다.

3. RQ2: 오류·보류 양상과 최종 결과 연결
A. 주 평가 9항목의 경로 (항목 단위, 중복 없는 최종 상태)
- 사토·순성토 2건: 정답 산출서 셀이 전처리에서 제외되어 정답 관계 경로 미도달 (22.2%).
- 나머지 7건: 구성 관계는 검색·대응에서 유지됐으나 검증 제약을 통과하지 못해 보류 (77.8%).
- 따라서 9건 모두 최종 판정이 없지만, 9건을 수치 오판으로 세지 않는다.
- 항목별 원문 셀과 보류 상태는 rq2_item_trace.tsv에 기록했다.

B. 전체 수용 후보의 최초 보류 (쌍 단위, 106쌍)
- 작업 의미 조건 미통과 104/106 (98.1%).
- 수치 역할·단위·다중성 조건 미통과 2/106 (1.9%).
이 빈도는 순차 제약 트리에서 먼저 만난 보류다. 실제 문서 작업이 다르다는 정답이 아니다.
전체 후보 중 상당수가 미검토이므로 104건을 정답 관계 실패 104건으로 표현하지 않는다.
여러 조건이 동시에 미충족일 수 있으며 검사 순서를 바꾸면 최초 보류 빈도도 달라질 수 있다.

C. 함께 관측한 연결·표현 문제 (서로 중복 가능, 합산 금지)
- 필수 근거 누락 548건은 필드 인스턴스 수이며 셀 수가 아니다.
- 횡단 시트 161개가 Other로 출력됐으나 모든 셀이 수량인 것은 아니므로 161개 오분류로 단정하지 않는다.
- 207셀 중 28셀·22항목만 검색 입력에 남았다. 입력 전체 손실률을 정답 관계 손실률로 대신하지 않는다.
- 터파기·되메우기가 혼합된 그룹 6건은 수량 역할 분리 문제를 보여준다.
- 집계 대표 셀은 제외됐어도 구성 셀이 남은 2관계는 후보 경로가 유지된다.
- 수식 경로 28셀의 스냅샷에 명시 수식이 없다. 저장값 reader로 원본 수식 부재를 확정하지 않는다.
- 검증의 has_comparison·metadata_compatible·period_known은 각각 0/106이다.
- alignment_confirmed=False 등 고정값과 실험 반올림 규칙 미구현은 응용 코드의 한계다.

4. 제한적 비교 실험과 해석 범위
SMUTF 동일 32특징 분류기에서 태그 특징 2개를 0으로 만든 진단은 실행했다.
태그 사용 시 수용 쌍은 115→106, 알려진 정답 구성 관계 15/17은 유지됐다.
제외된 9쌍은 미검토이므로 오탐 감소나 정확도 개선으로 해석하지 않는다.
이 진단은 병목 단계 출력을 정답으로 교체한 End-to-End oracle 실험과 다르다.
현재 결과만으로 ‘가장 영향력 있는 모듈’을 확정하거나 구조 5→3 변경을 정당화하지 않는다.

5. 이번 실험에서 주장할 수 있는 결론
초기 응용 파이프라인은 이 데이터에서 필요한 수량 관계와 검증 근거를 끝까지 연결하지 못했다.
후속 baseline 비교의 우선 검토 대상은 (1) 수량 역할·계층·원문 근거를 보존하는 항목 표현,
(2) 직접·집계 관계를 표현하는 문서 간 대응, (3) 명시적인 수치 비교 규칙 및 보류 처리다.
이는 관찰 근거에 따른 검토 우선순위이며 해당 기술 도입의 개선 효과를 입증한 결론은 아니다.
이 결과를 Sudowoodo·SMUTF·PALADIN 원 논문의 일반 성능이나 한계로 확대하지 않는다.

6. 발표용 8페이지 구성
1 실험 목적·RQ·범위: 초기 방법의 수행 가능성과 실패 경로를 평가
2 데이터·정답·비교 규칙: 2파일/3시트/9관계, 정상만 존재, 수량 대응의 한계
3 실행 조건·원 구현과 차이: 4개 분리 환경, 입력·연결 변경, 새 오류 설명 단계
4 RQ1 단계별 결과: 위 성능표와 지표별 분모
5 검색·대응 비교: Top-K, SSL 전후, 태그 제거 진단과 미검토 쌍
6 RQ2 항목별 경로: 9→정답 관계 경로 7 유지+2 미도달→7 보류→판정 0
7 코드·데이터 한계: 제약 불일치, 수식 접근, 정상 편향, 의미 정답 미완성
8 결론·후속 baseline 선정 기준: 관계 표현·근거 보존·규칙 실행·재현성과 유지보수

7. 종료 범위 및 남겨야 할 한계
이번 고정 원본 실행의 기술적 결과 보고는 위 범위로 정리할 수 있다.
매칭 Precision/F1, 불일치 탐지 성능, 독립 설명 품질을 주장하려면 별도 정답·평가가 필요하다.
이를 무조건 추가 실행할 필수 과제로 확대하지 않고 이번 미평가 범위로 명시한다.
실제 원본 오류를 탐지했다거나 최종 정상 판정을 9건 성공했다는 표현은 사용하지 않는다.
후속 방법을 고르더라도 이번 결과·정답·원시 출력을 덮어쓰지 않고 비교 기준으로 보존한다.

근거: extraction_summary.txt, retrieval_evaluation.json, alignment_evaluation.json,
verification_evaluation.json, explanation_summary.txt. 모든 경로는 reports/ 기준.
''')
progress=json.loads((REPORT/'experiment_progress.json').read_text())
progress['rq_reporting']={'status':'descriptive_rq1_rq2_synthesis_completed','report':'reports/rq1_rq2_report.txt','item_trace':'reports/rq2_item_trace.tsv','independent_review':'not_performed','precision_f1':'not_evaluable_with_current_reviewed_labels','stage_causal_effect':'not_estimated'}
(REPORT/'experiment_progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2)+'\n')
overview=(REPORT/'run_overview.txt').read_text().replace('원인 개선 효과는 oracle/ablation 미실행이므로 빈도만으로 확정하지 않음.','단계별 정답 출력 교체 실험은 미실행. 태그 특징 제거 진단과 구분하며 인과적 개선 효과는 미확정.')
if 'rq1_rq2_report.txt' not in overview:
    overview+='\nRQ1·RQ2 통합 정리 완료: reports/rq1_rq2_report.txt\n항목별 경로: reports/rq2_item_trace.tsv\n'
(REPORT/'run_overview.txt').write_text(overview)
print('RQ report built; checked 9 item outcomes, 106 pair outcomes, and zero decision coverage.')

if __name__ == '__main__':
    pass
