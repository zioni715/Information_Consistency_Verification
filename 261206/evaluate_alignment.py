"""Assess quantity-reference acceptance; unreviewed pairs are not negatives."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE / 'modules/smutf'


def main():
    items = json.loads((ROOT / 'input/items.json').read_text())
    by_id = {i['id']: i for i in items}
    mapping = {(c['sheet_id'], c['cell']): i['id'] for i in items for c in i['cells']}
    truth = json.loads((BASE / 'ground_truth/quantity_reference_v1.json').read_text())['records']
    refs, known = [], set()
    for r in truth:
        left = mapping.get(('d01_s002', r['bill_source']['quantity_cell']))
        rights = [mapping.get(('d02_s001', v['cell'])) for v in r['contributing_source_values']]
        refs.append({'id': r['id'], 'left': left, 'rights': rights})
        known.update((left, right) for right in rights if left and right)
    outputs, pending = [], []
    for alias in ['distilbert', 'distilbert_multilingual']:
        path = ROOT / 'results' / alias / 'scored_pairs.jsonl'
        if not path.exists():
            continue
        predictions = [json.loads(s) for s in path.read_text().splitlines()]
        variants = []
        for field in ['smutf_base_match', 'smutf_provisional_match', 'smutf_tag_zeroed_match']:
            accepted = {(p['left_id'], p['right_id']) for p in predictions if p[field]}
            details = []
            for r in refs:
                hits = [bool(r['left'] and right and (r['left'], right) in accepted) for right in r['rights']]
                details.append({**r, 'accepted_source_relations': hits, 'whole_relation_accepted': all(hits)})
            variants.append({'variant': field, 'accepted_pairs': len(accepted),
                             'accepted_known_positive_pairs': len(accepted & known),
                             'available_known_positive_pairs': len(known),
                             'source_relation_hits': sum(sum(r['accepted_source_relations']) for r in details),
                             'source_relation_denominator': sum(len(r['rights']) for r in refs),
                             'complete_relations': sum(r['whole_relation_accepted'] for r in details),
                             'relation_denominator': len(refs),
                             'accepted_unreviewed_pairs': len(accepted - known),
                             'precision': None, 'f1': None, 'relations': details})
        for p in predictions:
            if p['smutf_provisional_match'] and (p['left_id'], p['right_id']) not in known:
                pending.append({'model': alias, 'left_id': p['left_id'], 'right_id': p['right_id'],
                                'left': by_id[p['left_id']]['features'], 'right': by_id[p['right_id']]['features'],
                                'left_cells': [c['cell'] for c in by_id[p['left_id']]['cells']],
                                'right_cells': [c['cell'] for c in by_id[p['right_id']]['cells']],
                                'score': p['smutf_tag_score'], 'review_label': None})
        outputs.append({'model': alias, 'scored_pairs': len(predictions), 'variants': variants})
    report = {'status': 'quantity_positive_reference_acceptance_only', 'results': outputs,
              'metric_notes': ['수량 대응 정답의 수용 여부이며 전체 의미·규격 동등성 평가는 아님.',
                               '비정답 후보에 대한 완전한 부정 정답이 없어 Precision/F1 미산출.',
                               '여러 구성 셀을 묶는 집계 연산을 모델이 생성했다는 뜻이 아님.',
                               '두 검색 경로는 Top-20에서 같은 117쌍이므로 매칭 점수는 동일할 수 있음.']}
    (BASE / 'reports/alignment_evaluation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    (BASE / 'reports/alignment_pending_review.json').write_text(json.dumps(pending, ensure_ascii=False, indent=2))
    for r in outputs:
        print(r['model'], [(v['variant'], v['accepted_pairs'], v['complete_relations'], v['accepted_unreviewed_pairs']) for v in r['variants']])


if __name__ == '__main__':
    main()
