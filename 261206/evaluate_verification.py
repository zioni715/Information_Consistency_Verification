"""Report deferred verification separately from consistency and inconsistency."""
import hashlib
import json
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
P = BASE / 'modules/paladin'


def readlines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def main():
    items = json.loads((BASE / 'modules/smutf/input/items.json').read_text())
    mapping = {(c['sheet_id'], c['cell']): i['id'] for i in items for c in i['cells']}
    reference = json.loads((BASE / 'ground_truth/quantity_reference_v1.json').read_text())
    records = readlines(P / 'results/pair_observations.jsonl')
    outputs = readlines(P / 'results/distilbert_pair_results.jsonl')
    statuses = {(r['left_id'], r['right_id']): r['paladin_status'] for r in outputs}
    rows = []
    for r in reference['records']:
        left = mapping.get(('d01_s002', r['bill_source']['quantity_cell']))
        rights = [mapping.get(('d02_s001', v['cell'])) for v in r['contributing_source_values']]
        terminal = [statuses.get((left, right)) if left and right else None for right in rights]
        rows.append({'id': r['id'], 'reference_quantity_label': r['quantity_consistency_label'],
                     'left_id': left, 'right_ids': rights, 'pair_statuses': terminal,
                     'outcome': 'not_reached_upstream' if any(right is None for right in rights)
                     else 'deferred_before_numerical_decision',
                     'predicted_quantity_label': None})
    conditions = {f: {'true': sum(bool(r[f]) for r in records), 'total': len(records)}
                  for f in ['same_project', 'operation_overlap', 'has_comparison', 'metadata_compatible', 'period_known']}
    report = {'status': 'verification_executed_all_quantity_decisions_unavailable',
              'pair_terminal_counts': dict(Counter(r['paladin_status'] for r in outputs)),
              'quantity_items': rows, 'quantity_item_outcomes': dict(Counter(r['outcome'] for r in rows)),
              'quantity_decision_coverage': {'numerator': 0, 'denominator': len(rows), 'rate': 0},
              'answered_quantity_accuracy': None,
              'condition_flags_all_pairs': conditions,
              'condition_note': '전체 쌍에 대한 조건 플래그. 순차 트리의 최초 보류 사유 빈도와 구분.',
              'limitations': ['확정 수량 판정이 없어 정상/불일치 정확도나 불일치 탐지 Recall을 보고하지 않음.',
                             'XLS reader는 저장값만 제공. 스냅샷 수식 부재를 원본에 수식이 없다는 증거로 쓰지 않음.',
                             '현재 연결 코드의 alignment_confirmed=False와 confirmed_document_errors=0은 보수적 고정값. 검증된 오류 0건이라는 실증 결과가 아님.',
                             '기존 near 함수는 반올림 규칙을 구현하지 않음. 이번에는 그 수치 비교 단계에도 도달하지 못함.',
                             '결과는 현재 응용 코드·제약조건의 평가이며 PALADIN 논문 자체의 성능 평가가 아님.']}
    for entry in json.loads((BASE / 'protocol/verification_source_manifest.json').read_text()):
        assert hashlib.sha256((BASE.parent / entry['copy']).read_bytes()).hexdigest() == entry['sha256']
    (BASE / 'reports/verification_evaluation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    lines = ['Numerical Consistency Verification 결과', '',
             '본 실행: 확정 원문 범위에서 전달된 22항목, 고유 후보 106쌍.',
             '두 모델 경로가 동일 쌍을 전달하므로 독립 212쌍으로 집계하지 않음.',
             '기존 범위 휴리스틱만 적용하면 0쌍. 이는 별도 연결 진단으로 보존.', '',
             '순차 제약 트리의 최초 보류:',
             '- 작업 의미 조건 미통과: 104쌍. 실제 작업이 다르다는 정답 판정이 아님.',
             '- 수치 역할/단위/다중성 조건 미통과: 2쌍.',
             '- 수식 경로: 28개 추출 셀 모두 스냅샷에 명시 수식이 없어 보류.',
             '- BFS/DFS 결과 동일.', '',
             '주 평가 9항목:',
             '- 7항목: 구성 관계는 전달됐으나 최종 수치 판정 전에 보류.',
             '- 2항목(반입·반출): 앞 단계에서 제외되어 도달하지 못함.',
             '- 최종 수량 판정 도달률: 0/9. 답변한 항목의 수치 정확도: N/A.', '',
             '전체 후보의 조건 플래그(최초 보류와 구분):']
    lines += [f'- {f}: {v["true"]}/{v["total"]}' for f, v in conditions.items()]
    lines += ['', '해석 및 한계:', *['- ' + s for s in report['limitations']], '',
              '현재 상태를 문서 오류 없음/성능 100%로 표현하지 않음. 보류·미도달을 분리하여 보고.']
    (BASE / 'reports/verification_summary.txt').write_text('\n'.join(lines) + '\n')
    print(json.dumps(report['quantity_item_outcomes'], ensure_ascii=False))
    print('최종 수량 판정 도달률 0/9; 답변 정확도 N/A')


if __name__ == '__main__':
    main()
