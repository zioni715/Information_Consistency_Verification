"""Record explicit user reviews and build source-only input specification."""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2))


def main():
    inv = json.loads((BASE / 'inventory/evaluation_items.json').read_text())
    review = json.loads((BASE / 'inventory/relation_review.json').read_text())
    context = json.loads((BASE / 'inventory/supporting_source_cells.json').read_text())
    previous = json.loads((BASE / 'ground_truth/reviewed_correspondences.json').read_text())
    old = {x['item_id']: x for x in previous['accepted_quantity_correspondences']}
    accepted = []
    for r in review['relations']:
        row = int(r['item_id'][-3:])
        entry = dict(old.get(r['item_id'], r))
        entry.update(quantity_match_label=True, full_entity_equivalence_label=None,
                     label_status='quantity_correspondence_reviewed_by_user',
                     semantic_review='accepted_for_project_quantity_correspondence_only',
                     precision_review='pending', final_label=None, reviewer='user')
        entry['bill_source'] = {'file': inv['manifest'][0]['file'], 'sheet': '공종별내역서',
                                'name_cell': f'A{row}', 'specification_cell': f'B{row}',
                                'quantity_cell': f'D{row}'}
        entry['takeoff_source'] = {'file': inv['manifest'][1]['file'], 'sheet': '전체토공집계표'}
        entry['takeoff_source']['sheet'] = '전체토공집계표'
        entry['takeoff_source']['quantity_cell'] = r['takeoff_cell']
        entry['relation_type'] = ('aggregation' if row in (28, 31) else
                                  'derived_quantity' if row in (34, 35) else 'direct_quantity')
        entry['direction'] = 'bill_to_takeoff'
        entry['contributing_cells'] = ([f'G{i}' for i in range(5, 10)] if row == 28 else
                                       [f'I{i}' for i in range(5, 10)] if row == 31 else [])
        entry['pending'] = ['프로젝트 적용 수량 처리 기준', '전체 항목의 의미·규격 동등성']
        if row in (34, 35):
            entry['pending'].append('운반거리 L=20km 근거')
        entry['review_evidence'] = ('사용자가 해당 프로젝트의 수량 대응을 인정. '
                                    '구조물 터파기·되메우기는 5공종 집계 대응. 전체 매칭으로 확장 금지.')
        accepted.append(entry)
    save(BASE / 'ground_truth/reviewed_correspondences.json', {
        'status': 'quantity_correspondences_reviewed_final_numerical_labels_pending',
        'accepted_quantity_correspondences': accepted, 'remaining_semantic_review_count': 0,
        'note': '독립 전문가 검수로 주장하지 않음. 수량 대응만 사용자 검토 완료. 최종 수치 판정 미확정.'})
    stages = [('Information Extraction', 'Schema-to-JSON'),
              ('Semantic Candidate Retrieval', 'Sudowoodo'),
              ('Cross-document Item Alignment', 'SMUTF'),
              ('Numerical Consistency Verification', 'PALADIN'),
              ('Error Explanation', None)]
    save(BASE / 'protocol/stage_mapping.json', {
        'stages': [{'number': i, 'name': name, 'implementation': impl,
                    'implementation_status': 'existing' if impl else 'not_located_as_separate_module'}
                   for i, (name, impl) in enumerate(stages, 1)],
        'explanation_note': '검증 보류 사유와 오류 설명을 구분한다.'} )
    mapping = json.loads((BASE / 'protocol/stage_mapping.json').read_text())
    mapping['explanation_note'] = 'PALADIN의 reason에는 검증 보류 사유가 포함됨. 오류 설명 단계 전체의 구현·성능으로 간주하지 않음.'
    save(BASE / 'protocol/stage_mapping.json', mapping)
    bill_rows = []
    for r in inv['items']:
        bill_rows.append({'row': r['row'], 'cells': [c for c in r['source_cells']
                          if re.fullmatch(r'[A-R][0-9]+', c['cell'])]})
    # Only source cells and target coordinates: no accepted matches, formulas reconstructed
    # by the evaluator, human review labels or per-item judgments enter model inputs.
    sheets = [{'document_id': 'bill', 'sheet': '공종별내역서', 'rows': bill_rows,
               'target_quantity_cells': [f"D{x['row']}" for x in inv['items'] if x['kind'] == 'detail'],
               'header_note': '원본 헤더는 실행 입력 생성 시 추가 필요'}]
    for name, s in context['takeoff'].items():
        targets = [c['cell'] for r in s['rows'] for c in r['cells']
                   if isinstance(c['value'], (int, float)) and not isinstance(c['value'], bool)]
        sheets.append({'document_id': 'takeoff', 'sheet': name, 'rows': s['rows'],
                       'merges': s['merges'], 'numeric_target_cells': targets})
    save(BASE / 'input/source_input_spec.json', {
        'status': 'source_input_spec_not_executable_job', 'manifest': inv['manifest'],
        'sheets': sheets, 'note': '헤더·병합·표시형식 보존을 확인한 뒤 실제 모델 입력으로 변환. 임의 24셀 표본 사용 금지.'})
    assert len(accepted) == 9
    assert len(sheets[0]['target_quantity_cells']) == 9
    print('수량 대응 9건 사용자 검토 반영 / 5단계 매핑 / 정답 없는 입력 명세 저장')


if __name__ == '__main__':
    main()
