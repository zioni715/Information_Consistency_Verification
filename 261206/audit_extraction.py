"""Audit all extraction outputs without repairing predictions from source gold."""
import json
import re
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
MODULE = BASE / 'modules/schema_to_json'


def main():
    records, issues, sheets = [], [], []
    for p in sorted((BASE / 'input/jobs').glob('*.json')):
        job = json.loads(p.read_text())
        run = MODULE / 'runs' / job['id']
        source = {c['cell']: c['value'] for row in job['context_rows'] for c in row['cells']}
        rows = [json.loads(s) for s in (run / 'records.jsonl').read_text().splitlines()] if (run / 'records.jsonl').exists() else []
        expected = {r['cell_index']: r['cell_value_processed'] for r in job['numeric_cells']}
        counts = Counter(r['cell'] for r in rows)
        for r in rows:
            def issue(kind, **kwargs):
                issues.append({'sheet_id': job['id'], 'cell': r['cell'], 'kind': kind, **kwargs})
            if r['cell'] not in expected or r['value'] != expected.get(r['cell']):
                issue('unexpected_cell_or_value')
            for field in ['item_name', 'specification', 'unit', 'work_category', 'cost_component', 'period']:
                if r[field] != 'xx' and not r['evidence'].get(field):
                    issue('missing_evidence', attribute=field)
            for field, refs in r['evidence'].items():
                addresses = re.findall(r'\b[A-Z]+[1-9][0-9]*\b', str(refs))
                if not addresses or any(a not in source for a in addresses):
                    issue('evidence_outside_context', attribute=field)
        usages = Counter()
        responses = list(run.glob('pass_*_response.json'))
        for response in responses:
            for key, value in json.loads(response.read_text()).get('usage', {}).items():
                if isinstance(value, int):
                    usages[key] += value
        sheets.append({'id': job['id'], 'sheet': job['sheet'], 'targets': len(expected),
                       'returned': len(rows), 'missing': sorted(set(expected) - set(counts)),
                       'duplicate': [c for c, n in counts.items() if n > 1],
                       'extra': sorted(set(counts) - set(expected)),
                       'api_response_count': len(responses), 'usage': dict(usages),
                       'types': dict(Counter(r['type'] for r in rows)),
                       'row_roles': dict(Counter(r['row_role'] for r in rows))})
        records.extend(rows)
    (MODULE / 'extracted_cells.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in records))
    (MODULE / 'validation_issues.json').write_text(json.dumps(issues, ensure_ascii=False, indent=2))
    report = {'status': 'complete' if all(s['returned'] == s['targets'] and not s['missing'] and not s['duplicate'] and not s['extra'] for s in sheets) else 'incomplete',
              'target_cells': sum(s['targets'] for s in sheets), 'returned_cells': len(records),
              'sheets': sheets, 'issue_counts': dict(Counter(i['kind'] for i in issues)),
              'missing_evidence_by_field': dict(Counter(i['attribute'] for i in issues if i['kind'] == 'missing_evidence')),
              'note': '구조·원문 값·근거 좌표 존재 검사. 의미 정확도 및 근거 내용의 타당성 정답 평가는 아님.'}
    (BASE / 'reports/extraction_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
