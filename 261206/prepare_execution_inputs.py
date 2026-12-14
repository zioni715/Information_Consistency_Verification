"""Create extraction jobs from source documents without making API calls.

Uses the existing XLS reader and extraction job schema. No reviewed matches,
reconstructed formulas or final labels are read into model inputs.
"""
import hashlib
import html
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / 'modules/schema_to_json'))
from prepare_documents import read_xls, numeric


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2))


def text(value):
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value).strip()


def main():
    jobs, manifest = [], []
    formats = json.loads((BASE / 'inventory/cell_number_formats.json').read_text())
    format_map = {(r['file'], r['sheet'], r['cell']): r['number_format'] for r in formats}
    for doc, pattern in [('d01', '*내역서.XLS'), ('d02', '*03.토공.xls')]:
        paths = list((BASE / 'Documents').glob(pattern))
        assert len(paths) == 1
        path = paths[0]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest.append({'document_id': doc, 'file': str(path.relative_to(BASE)), 'sha256': digest})
        for index, s in enumerate(read_xls(path), 1):
            if doc == 'd01' and s['sheet'] != '공종별내역서':
                continue
            if doc == 'd01':
                lookup = {r['row']: {c['cell']: c['value'] for c in r['cells']} for r in s['rows']}
                start = next(n for n, v in lookup.items() if v.get(f'O{n}') == 'A01010')
                end = next(n for n, v in lookup.items() if n > start and v.get(f'O{n}'))
                s['rows'] = [{'row': r['row'], 'cells': [c for c in r['cells']
                             if re.fullmatch(r'[A-R][0-9]+', c['cell'])]}
                             for r in s['rows'] if r['row'] <= 3 or start <= r['row'] < end]
                target_coords = {f'D{n}' for n, v in lookup.items()
                                 if start <= n < end and v.get(f'R{n}')}
            else:
                target_coords = {c['cell'] for r in s['rows'] for c in r['cells']
                                 if c['kind'] not in ('date_serial', 'error', 'boolean') and numeric(c['value'])}
            all_cells = [c for r in s['rows'] for c in r['cells']]
            targets = [c for c in all_cells if c['cell'] in target_coords]
            anchors = {c['cell'] for c in all_cells}
            s['merges'] = [m for m in s['merges'] if m.split(':')[0] in anchors]
            for c in all_cells:
                fmt = format_map.get((path.name, s['sheet'], c['cell']))
                if fmt:
                    c['number_format'] = fmt
            sid = f'{doc}_s{index:03}'
            lines = [f'SOURCE: {path.relative_to(BASE)}', f'SHEET: {s["sheet"]}',
                     '원본 좌표를 유지하며 생략된 행을 인접 행으로 간주하지 않는다.',
                     '값은 원본 XLS의 저장값이다. 확인된 표시형식은 td의 number-format 속성에 기록한다.',
                     'MERGES: ' + ', '.join(s['merges']), '<table>']
            for r in s['rows']:
                lines.append(f'<tr row="{r["row"]}">' + ''.join(
                    f'<td cell="{c["cell"]}" number-format="{html.escape(c.get("number_format", "unrecorded"), quote=True)}">'
                    + html.escape(text(c['value'])) + '</td>' for c in r['cells']) + '</tr>')
            lines += ['</table>', 'TARGETS: ' + json.dumps(
                [{'cell': c['cell'], 'value': text(c['value'])} for c in targets], ensure_ascii=False)]
            table = '\n'.join(lines)
            job = {'id': sid, 'file': str(path.relative_to(BASE)), 'sheet': s['sheet'],
                   'available_numeric_cells': sum(numeric(c['value']) for c in all_cells),
                   'context_rows': s['rows'], 'table_processed': table, 'table_raw': table,
                   'cell_list_gold': [], 'numeric_cells': [
                       {'cell_value_processed': text(c['value']), 'cell_value_raw': c['value'],
                        'cell_index': c['cell'], 'cell_index_num': i} for i, c in enumerate(targets)]}
            assert len(targets) == len(target_coords)
            assert job['cell_list_gold'] == []
            save(BASE / 'input/jobs' / f'{sid}.json', job)
            save(BASE / 'input/source_snapshots' / f'{sid}.json', s)
            jobs.append({'id': sid, 'sheet': s['sheet'], 'target_count': len(targets),
                         'primary_bill_quantity_targets': len(targets) if doc == 'd01' else 0,
                         'source_context_numeric_targets': len(targets) if doc == 'd02' else 0,
                         'context_rows': len(s['rows']), 'input_characters': len(table)})
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    assert sum(x['primary_bill_quantity_targets'] for x in jobs) == 9
    save(BASE / 'input/preparation_audit.json', {'status': 'prepared_not_executed',
         'source_files': manifest, 'jobs': jobs, 'model_api_calls': 0,
         'legacy_reader_dependency': '261206/modules/schema_to_json/prepare_documents.py',
         'scope_note': '9항목은 문서 간 수량 검증 주 대상. 산출서의 숫자 셀 수를 독립적인 최종 평가 건수로 간주하지 않음.',
         'limitations': ['표시형식은 앞서 확인한 18셀에만 기록. 나머지는 unrecorded.',
                        'XLS 원수식 미확인. 재구성한 정답 계산식은 입력에 주입하지 않음.',
                        '실행 어댑터와 프롬프트 호환성 확인 및 최종 판정 기준 고정 필요.']})
    print(json.dumps(jobs, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
