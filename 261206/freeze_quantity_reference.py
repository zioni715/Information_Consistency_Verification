"""Freeze reviewed quantity reference; this is not a model evaluation result."""
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

BASE = Path(__file__).resolve().parent


def main():
    folder = BASE / 'ground_truth'
    reviewed = json.loads((folder / 'reviewed_correspondences.json').read_text())
    source = json.loads((BASE / 'inventory/supporting_source_cells.json').read_text())
    cells = {c['cell']: c['value'] for r in source['takeoff']['전체토공집계표']['rows'] for c in r['cells']}
    rule = {
        'id': 'quantity_integer_comparison_v1', 'status': 'user_confirmed',
        'precision': 0, 'rounding': 'ROUND_HALF_UP',
        'aggregation_order': 'sum_raw_values_then_round_once',
        'scope': '이번 실험의 비교 규칙; 공사의 공식 수량처리 규칙 아님',
        'raw_values': '원본 저장값과 원시 차이를 별도 보존',
        'unreviewed': ['공식 적용 기준 준수', '장비·규격 및 전체 항목 동등성'],
        'tie_note': '현재 9건에는 정확한 0.5 경계 사례가 없음. HALF_UP을 구현 규약으로 명시.',
    }
    records = []
    for r in reviewed['accepted_quantity_correspondences']:
        deps = r['contributing_cells'] or [r['takeoff_source']['quantity_cell']]
        raw = sum((Decimal(str(cells[a])) for a in deps), Decimal(0))
        compared = raw.quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        bill = Decimal(r['bill_quantity'])
        records.append({
            'id': r['item_id'], 'bill_source': r['bill_source'], 'takeoff_source': r['takeoff_source'],
            'name': r['name'], 'specification': r['specification'],
            'quantity_correspondence_review': 'accepted_by_user', 'relation_type': r['relation_type'],
            'direction': 'bill_to_takeoff', 'contributing_source_values': [
                {'cell': a, 'stored_value': cells[a]} for a in deps],
            'bill_raw_value': r['bill_quantity'],
            'takeoff_cached_value': str(cells[r['takeoff_source']['quantity_cell']]),
            'takeoff_comparison_raw_value': str(raw), 'bill_minus_raw': str(bill - raw),
            'takeoff_rounded_comparison_value': str(compared), 'rule_id': rule['id'],
            'quantity_consistency_label': 'consistent' if bill == compared else 'inconsistent',
            'project_rule_compliance_label': None, 'full_entity_equivalence_label': None,
            'calculation_evidence': r.get('calculation_evidence'),
            'label_basis': '사용자가 검토한 수량 대응에 실험 비교 규칙 적용. 모델 예측 결과가 아님.',
        })
    assert len(records) == 9 and len({r['id'] for r in records}) == 9
    assert all(r['quantity_consistency_label'] == 'consistent' for r in records)
    manifest = json.loads((BASE / 'input/preparation_audit.json').read_text())['source_files']
    for m in manifest:
        assert hashlib.sha256((BASE / m['file']).read_bytes()).hexdigest() == m['sha256']
    payload = {'version': 1, 'status': 'frozen_quantity_reference', 'rule': rule,
               'source_manifest': manifest, 'records': records,
               'counts': {'original_items': 9, 'consistent': 9, 'inconsistent': 0},
               'limitations': ['수량 정합성만의 정답이며 전체 항목 동등성 정답이 아님.',
                              '사용자 검토를 독립 전문가 검수로 표현하지 않음.',
                              '불일치 사례가 없어 원본만으로 불일치 탐지 Recall 평가 불가.']}
    path = folder / 'quantity_reference_v1.json'
    serialized = json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
    if path.exists() and path.read_text() != serialized:
        raise RuntimeError('Frozen reference differs; create a new version instead of overwriting.')
    path.write_text(serialized)
    (folder / 'quantity_reference_v1.sha256').write_text(hashlib.sha256(path.read_bytes()).hexdigest() + '\n')
    lines = ['수량 정합성 정답 v1 — 모델 실행 결과가 아님', '',
             '규칙: 원시값 보존, 집계는 원시값 합산 후 정수 반올림(ROUND_HALF_UP).',
             '공식 기준 준수·장비·규격 동등성은 미검토.', '',
             'ID | 항목 | 내역 수량 | 산출서 비교 원시값 | 반올림값 | 정답']
    for r in records:
        lines.append(' | '.join(str(r[k]) for k in ['id', 'name', 'bill_raw_value',
                     'takeoff_comparison_raw_value', 'takeoff_rounded_comparison_value', 'quantity_consistency_label']))
    (folder / 'quantity_reference_v1.txt').write_text('\n'.join(lines) + '\n')
    print('수량 정답 9건 고정: 일치 9 / 불일치 0. 원본 해시 확인 완료. 모델 성능 결과 아님.')


if __name__ == '__main__':
    main()
