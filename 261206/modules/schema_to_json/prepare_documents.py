"""Read original workbooks without modification; retain coordinates and cached values."""
import hashlib
import json
import math
import posixpath
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

import xlrd
from openpyxl.utils.cell import get_column_letter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def numeric(value):
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, (int, float)):
        return math.isfinite(value)
    return bool(re.fullmatch(r'[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?', str(value).strip()))


def read_xls(path):
    # Some supplied XLS files contain malformed external-sheet SUPBOOK names.
    # xlrd does not use these names to read cell values. Keep its initialized
    # external-reference state and skip only this metadata decoding failure.
    original = xlrd.book.Book.handle_supbook
    warnings = []
    def handle_supbook(book, data):
        try:
            return original(book, data)
        except UnicodeDecodeError:
            if not book._supbook_types or book._supbook_types[-1] != xlrd.book.SUPBOOK_EXTERNAL:
                raise
            warnings.append('Malformed external-sheet SUPBOOK name skipped; external links not resolved.')
    xlrd.book.Book.handle_supbook = handle_supbook
    try:
        book = xlrd.open_workbook(str(path), formatting_info=True, on_demand=True)
    finally:
        xlrd.book.Book.handle_supbook = original
    for s in book.sheets():
        rows = []
        for r in range(s.nrows):
            cells = []
            for c, cell in enumerate(s.row(r)):
                if cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK) or cell.value == '':
                    continue
                v = cell.value
                kind = {2: 'number', 3: 'date_serial', 4: 'boolean', 5: 'error'}.get(cell.ctype, 'text')
                if kind == 'error':
                    v = xlrd.error_text_from_code.get(v, str(v))
                cells.append({'cell': f'{get_column_letter(c+1)}{r+1}', 'value': v, 'kind': kind})
            if cells:
                rows.append({'row': r+1, 'cells': cells})
        merges = [f'{get_column_letter(c1+1)}{r1+1}:{get_column_letter(c2)}{r2}'
                  for r1, r2, c1, c2 in s.merged_cells]
        yield {'sheet': s.name, 'hidden': bool(s.visibility), 'rows': rows, 'merges': merges, 'reader_warnings': warnings,
               'formula_note': 'XLS values are saved calculation results; xlrd does not expose formulas.'}
        book.unload_sheet(s.name)
    book.release_resources()


def read_xlsx(path):
    with ZipFile(path) as z:
        strings = []
        if 'xl/sharedStrings.xml' in z.namelist():
            with z.open('xl/sharedStrings.xml') as f:
                for _, e in ET.iterparse(f, events=('end',)):
                    if e.tag == NS+'si':
                        strings.append(''.join(x.text or '' for x in e.iter(NS+'t')))
                        e.clear()
        rels = {e.attrib['Id']: posixpath.normpath(posixpath.join('xl', e.attrib['Target']))
                if not e.attrib['Target'].startswith('/') else e.attrib['Target'][1:]
                for e in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        sheets = ET.fromstring(z.read('xl/workbook.xml')).find(NS+'sheets')
        for s in sheets:
            rows, merges = [], []
            target = rels[s.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']]
            with z.open(target) as f:
                for _, e in ET.iterparse(f, events=('end',)):
                    if e.tag == NS+'row':
                        cells = []
                        for c in e.findall(NS+'c'):
                            t = c.attrib.get('t', 'n')
                            v = c.findtext(NS+'v')
                            formula = c.find(NS+'f')
                            kind = 'text'
                            if t == 's' and v is not None:
                                v = strings[int(v)]
                            elif t == 'inlineStr':
                                v = ''.join(x.text or '' for x in c.iter(NS+'t'))
                            elif t == 'b':
                                v, kind = v == '1', 'boolean'
                            elif t == 'e':
                                kind = 'error'
                            elif t == 'n' and v is not None:
                                try:
                                    v, kind = float(v), 'number'
                                except ValueError:
                                    pass
                            if v in (None, '') and formula is None:
                                continue
                            cell = {'cell': c.attrib['r'], 'value': v, 'kind': kind}
                            if formula is not None:
                                cell['formula'] = formula.text
                                cell['formula_attributes'] = formula.attrib
                                cell['cached_value_missing'] = v is None
                            cells.append(cell)
                        if cells:
                            rows.append({'row': int(e.attrib['r']), 'cells': cells})
                        e.clear()
                    elif e.tag == NS+'mergeCell':
                        merges.append(e.attrib['ref'])
                        e.clear()
            yield {'sheet': s.attrib['name'], 'hidden': s.attrib.get('state', 'visible') != 'visible',
                   'rows': rows, 'merges': merges,
                   'formula_note': 'XLSX formulas and saved results retained; not recalculated. Shared formula followers retain attributes.'}


def main():
    documents = sorted(p for p in (ROOT/'Documents').rglob('*') if p.suffix.lower() in ('.xls', '.xlsx'))
    inventory = []
    for fi, path in enumerate(documents, 1):
        doc = {'id': f'd{fi:02}', 'file': str(path.relative_to(ROOT)),
               'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'sheets': []}
        print(f'Reading {doc["id"]}: {path.name}', flush=True)
        reader = read_xls if path.suffix.lower() == '.xls' else read_xlsx
        for si, sheet in enumerate(reader(path), 1):
            sid = f'{doc["id"]}_s{si:03}'
            sheet.update({'id': sid, 'file': doc['file'], 'document_id': doc['id']})
            dump(HERE/'prepared'/f'{sid}.json', sheet)
            cells = [c for r in sheet['rows'] for c in r['cells']]
            stats = {k: sheet[k] for k in ('id', 'sheet', 'hidden')}
            stats.update({'nonempty_rows': len(sheet['rows']), 'nonempty_cells': len(cells),
                          'numeric_cells': sum(numeric(c['value']) and c['kind'] not in ('date_serial', 'error', 'boolean') for c in cells),
                          'error_cells': sum(c['kind'] == 'error' for c in cells),
                          'missing_formula_cache': sum(c.get('cached_value_missing', False) for c in cells),
                          'merged_ranges': len(sheet['merges']), 'preview': sheet['rows'][:16]})
            doc['sheets'].append(stats)
        inventory.append(doc)
        dump(HERE/'inventory.json', inventory)
        print(f'  {len(doc["sheets"])} sheets, {sum(s["numeric_cells"] for s in doc["sheets"])} numeric cells', flush=True)
    dump(HERE/'preparation_summary.json', {
        'files': len(inventory), 'sheets': sum(len(d['sheets']) for d in inventory),
        **{k: sum(s[k] for d in inventory for s in d['sheets']) for k in
           ('nonempty_rows', 'nonempty_cells', 'numeric_cells', 'error_cells', 'missing_formula_cache')},
    })


if __name__ == '__main__':
    main()
