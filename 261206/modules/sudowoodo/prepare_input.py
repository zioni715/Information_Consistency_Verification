"""Adapt the copied Schema-to-JSON output; never read or correct source Excel."""
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')


def clean(value):
    return ' '.join(str(value).split())


def main():
    raw = [json.loads(s) for s in (HERE/'input/extracted_cells.jsonl').read_text().splitlines()]
    issue_index = defaultdict(list)
    for issue in json.loads((HERE/'input/validation_issues.json').read_text()):
        issue_index[(issue['sheet_id'], issue.get('cell'))].append(issue)
    groups, excluded = defaultdict(list), []
    for rec in raw:
        reason = None
        if rec['row_role'] != 'item':
            reason = 'not_item_row'
        elif rec['type'] == 'Other':
            reason = 'Other_type'
        elif rec['item_name'] == 'xx' or not rec['item_name'].strip():
            reason = 'missing_item_name'
        if reason:
            excluded.append({'sheet_id': rec['sheet_id'], 'cell': rec['cell'], 'reason': reason})
            continue
        row = int(re.search(r'\d+$', rec['cell']).group())
        key = (rec['source_file'], rec['source_sheet'], row, clean(rec['item_name']), clean(rec['specification']))
        groups[key].append(rec)
    items = []
    for n, (key, cells) in enumerate(sorted(groups.items()), 1):
        file, sheet, row, name, spec = key
        units = sorted({clean(c['unit']) for c in cells if c['type']=='Quantity' and c['unit'] != 'xx'})
        categories = sorted({clean(c['work_category']) for c in cells if c['work_category'] != 'xx'})
        features = {'item_name': name, 'specification': spec,
                    'quantity_unit': ' / '.join(units) or 'xx', 'work_category': ' / '.join(categories) or 'xx'}
        text = ' '.join('COL %s VAL %s' % (k, v) for k, v in features.items())
        flags = [issue for c in cells for issue in issue_index[(c['sheet_id'], c['cell'])]]
        items.append({'id': 'item_%05d' % n, 'document_id': cells[0]['sheet_id'].split('_')[0],
                      'document_group': file.split('/')[1], 'source_file': file, 'source_sheet': sheet,
                      'source_row': row, 'features': features, 'text': text, 'upstream_issues': flags,
                      'cells': cells})
    dump(HERE/'items.json', items)
    dump(HERE/'excluded_cells.json', excluded)
    (HERE/'train_no_label.txt').write_text('\n'.join(i['text'] for i in items)+'\n', encoding='utf-8')
    # Exact-text duplicates remain separate source items, but need not be repeated
    # in unsupervised training. Preserve the full source mapping in items.json.
    unique = list(dict.fromkeys(i['text'] for i in items))
    (HERE/'train_unique.txt').write_text('\n'.join(unique)+'\n', encoding='utf-8')
    dump(HERE/'input_summary.json', {'input_cells': len(raw), 'included_cells': sum(len(i['cells']) for i in items),
         'excluded_cells': len(excluded), 'exclusion_reasons': dict(Counter(r['reason'] for r in excluded)),
         'items': len(items), 'unique_training_texts': len(unique),
         'items_with_upstream_issues': sum(bool(i['upstream_issues']) for i in items),
         'items_by_document': dict(Counter(i['document_id'] for i in items)),
         'input_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (HERE/'input').glob('*')}})
    print((HERE/'input_summary.json').read_text())


if __name__ == '__main__':
    main()
