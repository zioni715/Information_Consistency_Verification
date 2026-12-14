"""Evaluate item-level predictions against frozen reference.

Input JSON: {"predictions": [{"id": "bill_earthwork_r023",
"status": "consistent", "quantity_correspondence_correct": true,
"evidence_correct": true}]}. The two correctness fields must come from
an evaluator/reviewer, never from the model grading its own response.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent


def evaluate(predictions, reference):
    truth = {r['id']: r['quantity_consistency_label'] for r in reference['records']}
    grouped = {}
    for p in predictions:
        grouped.setdefault(p['id'], []).append(p)
    extras = sorted(set(grouped) - set(truth))
    counts = Counter()
    items = []
    allowed = {'consistent', 'inconsistent', 'deferred', 'failed'}
    for iid, label in truth.items():
        found = grouped.get(iid, [])
        if not found:
            outcome = 'missing'
        elif len(found) != 1:
            outcome = 'duplicate'
        elif found[0].get('status') not in allowed:
            outcome = 'invalid_status'
        else:
            outcome = found[0]['status']
        counts[outcome] += 1
        correct = outcome == label
        counts['quantity_correct'] += correct
        p = found[0] if len(found) == 1 else {}
        adjudicated = isinstance(p.get('quantity_correspondence_correct'), bool) and isinstance(p.get('evidence_correct'), bool)
        success = correct and p.get('quantity_correspondence_correct') is True and p.get('evidence_correct') is True
        counts['end_to_end_reviewed'] += adjudicated
        counts['end_to_end_success'] += success
        items.append({'id': iid, 'truth': label, 'outcome': outcome,
                      'quantity_correct': correct, 'end_to_end_reviewed': adjudicated,
                      'end_to_end_success': success})
    n = len(truth)
    return {'denominator': n, 'counts': dict(counts), 'extra_ids': extras,
            'quantity_decision_accuracy': counts['quantity_correct'] / n,
            'decision_coverage': (counts['consistent'] + counts['inconsistent']) / n,
            'end_to_end_success_rate': counts['end_to_end_success'] / n if counts['end_to_end_reviewed'] == n else None,
            'inconsistency_detection_recall': None,
            'inconsistency_recall_note': '원본 정답에 불일치가 없어 정의할 수 없음.',
            'items': items}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('predictions', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    ref_path = BASE / 'ground_truth/quantity_reference_v1.json'
    expected = (ref_path.with_suffix('.sha256')).read_text().strip()
    assert hashlib.sha256(ref_path.read_bytes()).hexdigest() == expected
    ref = json.loads(ref_path.read_text())
    result = evaluate(json.loads(args.predictions.read_text())['predictions'], ref)
    result['inconsistency_recall_note'] = '원본 정답에 불일치가 없어 정의할 수 없음.'
    result['reference_sha256'] = expected
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
