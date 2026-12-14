"""Evaluate frozen quantity relation coverage; no gold is fed into retrieval."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE / 'modules/sudowoodo'


def main():
    items = json.loads((ROOT / 'items.json').read_text())
    cell_to_item = {(c['sheet_id'], c['cell']): i['id'] for i in items for c in i['cells']}
    refs = json.loads((BASE / 'ground_truth/quantity_reference_v1.json').read_text())['records']
    relations = []
    for r in refs:
        left = cell_to_item.get(('d01_s002', r['bill_source']['quantity_cell']))
        required = [v['cell'] for v in r['contributing_source_values']]
        relations.append({'id': r['id'], 'left_id': left,
                          'representative_cell': r['takeoff_source']['quantity_cell'],
                          'required_source_cells': required,
                          'target_item_ids': [cell_to_item.get(('d02_s001', c)) for c in required]})
    reports = []
    for alias in ['distilbert', 'distilbert_multilingual']:
        for stage in ['pretrained', 'ssl']:
            path = ROOT / 'results' / alias / stage / 'candidates.jsonl'
            if not path.exists():
                continue
            candidates = [json.loads(s) for s in path.read_text().splitlines()]
            metrics = []
            for k in [1, 5, 10, 20]:
                pairs = {(p['left_id'], p['right_id']) for p in candidates if p['rank_for_right'] <= k}
                rows = []
                for r in relations:
                    hits = [bool(r['left_id'] and right and (r['left_id'], right) in pairs)
                            for right in r['target_item_ids']]
                    rows.append({**r, 'source_edge_hits': hits, 'complete_relation_covered': all(hits)})
                numerator = sum(sum(r['source_edge_hits']) for r in rows)
                denominator = sum(len(r['source_edge_hits']) for r in rows)
                metrics.append({'k': k, 'candidate_pair_count': len(pairs),
                                'quantity_source_edge_hits': numerator, 'quantity_source_edges': denominator,
                                'source_edge_recall_at_k': numerator / denominator,
                                'complete_relations': sum(r['complete_relation_covered'] for r in rows),
                                'relations': len(rows), 'relation_coverage_at_k': sum(r['complete_relation_covered'] for r in rows) / len(rows),
                                'items': rows})
            reports.append({'model': alias, 'stage': stage, 'metrics': metrics})
    output = {'status': 'retrieval_quantity_relation_evaluation',
              'retrieval_direction': '산출서 항목별로 내역서 후보를 검색(rank_for_right)',
              'relation_direction': '내역서 항목 → 대응 산출서 셀/집계 구성 셀',
              'metric_definition': '집계 2건은 사용자 검토된 5개 구성 셀 각각의 후보 포함과 전체 포함을 평가. 대표 집계 셀은 전처리 생존 진단과 구분.',
              'limitations': ['수량 관계의 구조적 후보 포함률이며 전체 의미·규격 매칭 성능 아님.',
                             '같은 항목에 서로 다른 작업 셀이 묶여도 셀→항목 매핑으로 후보 포함은 인정. 혼합 그룹 문제는 별도 오류.',
                             '내역서 후보 9개보다 K=20이 커 후보 감축 효과 없음.',
                             '정답 제외 사례도 분모에서 제거하지 않음.'], 'results': reports}
    (BASE / 'reports/retrieval_evaluation.json').write_text(json.dumps(output, ensure_ascii=False, indent=2))
    for r in reports:
        print(r['model'], r['stage'], [(m['k'], m['quantity_source_edge_hits'], m['quantity_source_edges'], m['complete_relations']) for m in r['metrics']])


if __name__ == '__main__':
    main()
