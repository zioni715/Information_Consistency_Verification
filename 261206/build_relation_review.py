"""Build provisional relations from saved source cells; no model execution."""
import json
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parent / 'inventory'


def main():
    scope = json.loads((BASE / 'scope_proposal.json').read_text())
    source = json.loads((BASE / 'supporting_source_cells.json').read_text())
    sheets = source['takeoff']
    cells = {name: {c['cell']: c['value'] for r in s['rows'] for c in r['cells']}
             for name, s in sheets.items()}
    c = cells['전체토공집계표']
    d = lambda address: Decimal(str(c[address]))
    specs = [
        ('structure_excavation', 'G13', 'SUM(G5:G9)', sum((d(f'G{r}') for r in range(5, 10)), Decimal(0))),
        ('structure_backfill', 'I13', 'SUM(I5:I9)', sum((d(f'I{r}') for r in range(5, 10)), Decimal(0))),
        ('all_excavation', 'L13', 'G13+H13', d('G13') + d('H13')),
        ('export_soil', 'F16', 'L13-I13', d('L13') - d('I13')),
        ('import_soil', 'F18', 'B13+(C13+D13+J13)/0.875',
         d('B13') + (d('C13') + d('D13') + d('J13')) / Decimal('0.875')),
    ]
    checks = []
    for name, target, expression, result in specs:
        checks.append({'id': name, 'sheet': '전체토공집계표', 'target': target,
                       'candidate_expression': expression, 'computed': str(result),
                       'cached_value': str(d(target)), 'difference': str(result - d(target)),
                       'status': 'arithmetic_reconstruction_not_original_excel_formula'})
    relations = []
    for item in scope['quantity_comparison']:
        row = int(item['item_id'][-3:])
        derived = row in (28, 31, 34, 35)
        relations.append({**item, 'relation_candidate': 'derived_quantity' if derived else 'direct_quantity',
                          'semantic_review': 'pending', 'precision_review': 'pending',
                          'final_label': None,
                          'notes': '수량 대응 후보이며 규격·시공조건 전체의 동등성을 증명하지 않는다.'})
    output = {'status': 'human_review_required_not_ground_truth', 'relations': relations,
              'calculation_checks': checks,
              'important_distinctions': [
                  '단일 집계 셀 대응과 여러 기여 셀의 계산 의존관계는 구분한다.',
                  '복수 계산 의존값이 있다는 사실만으로 1:N 엔티티 매칭의 필요성이 입증되지 않는다.',
                  '산출서 0.875는 원문 B18에 명시. 해당 규칙의 공학적 적합성은 미검토.',
                  'L=20km, 굴삭기 및 래머 규격은 현재 수량산출서만으로 모두 확인할 수 없다.',
                  '원본 9항목은 정수 반올림 가정하에 모두 수량이 맞는 후보이므로 오류 탐지 Recall 평가용 불일치 정답이 확보된 것은 아니다.']}
    (BASE / 'relation_review.json').write_text(json.dumps(output, ensure_ascii=False, indent=2))
    lines = ['항목 대응 및 계산 관계 검토표 — 정답 미확정', '',
             '원문 내역서: 공종별내역서 / 상대 문서: 전체토공집계표',
             '행 | 항목·규격 | 내역 수량 | 산출서 후보 셀 | 저장 수량']
    for r in relations:
        lines.append(f"{r['item_id'][-3:]} | {r['name']} ({r['specification']}) | {r['bill_quantity']} | {r['takeoff_cell']} | {r['takeoff_quantity']}")
    lines += ['', '계산 재구성(엑셀 원수식 확인 결과가 아님):']
    for check in checks:
        lines.append(f"{check['target']} 후보식: {check['candidate_expression']} = {check['computed']} / 저장값 {check['cached_value']}")
    lines += ['', '검토 쟁점:', *output['important_distinctions'], '',
              '사람에게 확인할 내용:',
              '1. 위 9항목의 수량 대응 해석에 다른 의견이 있는가? 모르는 항목은 미검토 유지.',
              '2. 사토=반출토량, 순성토=반입토량으로 해석하는 것이 해당 문서 맥락에서 적절한가?',
              '3. 정수 표시 기준 비교와 적용 기준 준수 판정을 분리하는 평가안 검토.']
    (BASE / 'relation_review.txt').write_text('\n'.join(lines) + '\n')
    assert len(relations) == 9
    assert all(abs(Decimal(x['difference'])) < Decimal('0.00000001') for x in checks)
    print('9개 대응 후보 및 5개 계산 관계 기록. 저장값과 재계산값 차이 모두 1e-8 미만.')


if __name__ == '__main__':
    main()
