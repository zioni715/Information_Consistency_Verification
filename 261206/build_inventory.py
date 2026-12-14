"""Read-only source inventory. Run with the dedicated 261206 s2j environment.

Reuses only the existing XLS reader; does not run models or alter prior runs.
"""
import hashlib
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / 'modules/schema_to_json'))
from prepare_documents import read_xls


def main():
    documents = {}
    manifest = []
    for pattern, key in [('*내역서.XLS', 'bill'), ('*03.토공.xls', 'takeoff')]:
        paths = list((BASE / 'Documents').glob(pattern))
        assert len(paths) == 1
        path = paths[0]
        documents[key] = {s['sheet']: s for s in read_xls(path)}
        manifest.append({'id': key, 'file': str(path.relative_to(BASE)),
                         'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    sheet = documents['bill']['공종별내역서']
    rows = {r['row']: r for r in sheet['rows']}
    values = lambda r: {c['cell']: c['value'] for c in r['cells']}
    start = next(n for n, r in rows.items() if values(r).get(f'O{n}') == 'A01010')
    end = next(n for n, r in rows.items() if n > start and values(r).get(f'O{n}'))
    # Manually inspected candidate locations, not adjudicated correspondence labels.
    candidates = {
        23: ['C4', 'C13'], 24: ['D4', 'D13'], 26: ['E4', 'E13'],
        28: ['G13', 'G5:G9'], 29: ['H10', 'H13'],
        31: ['I13', 'I5:I9'], 32: ['J10', 'J13'],
        34: ['F16', 'L15'], 35: ['F18'],
    }
    items = []
    parent = None
    for n, row in rows.items():
        if not start <= n < end:
            continue
        v = values(row)
        name = str(v.get(f'A{n}', '')).strip()
        kind = ('section_total' if n == start else 'detail' if v.get(f'R{n}')
                else 'subtotal' if name.startswith('.') and not name.startswith('..')
                else 'blank_or_auxiliary')
        if kind == 'subtotal':
            parent = name
        items.append({'id': f'bill_earthwork_r{n:03}', 'sheet': '공종별내역서',
                      'row': n, 'kind': kind, 'name': name,
                      'parent': parent if kind == 'detail' else None,
                      'specification': v.get(f'B{n}'), 'unit': v.get(f'C{n}'),
                      'quantity': v.get(f'D{n}'), 'total_unit_price': v.get(f'K{n}'),
                      'amount': v.get(f'L{n}'), 'item_code': v.get(f'R{n}'),
                      'candidate_takeoff_sheet': '전체토공집계표' if n in candidates else None,
                      'candidate_takeoff_cells': candidates.get(n, []),
                      'review_status': 'unreviewed', 'evaluation_inclusion': 'pending',
                      'source_cells': row['cells']})
    out = BASE / 'inventory'
    out.mkdir(exist_ok=True)
    payload = {'status': 'inventory_only_not_ground_truth', 'manifest': manifest,
               'scope': {'sheet': '공종별내역서', 'start_row': start, 'end_row_exclusive': end},
               'empty_rows': [n for n in range(start, end) if n not in rows],
               'items': items}
    payload['notes'] = ['대응 위치는 검토 후보이며 확정 정답이 아니다.',
                        '집계값과 세부 구성값은 대안적 검토 위치이며 중복 정답으로 확정하지 않는다.',
                        '건축 관련 값도 반입·반출토량의 계산 근거로 보존한다.',
                        'XLS 수치는 저장된 계산 결과이며 수식과 반올림 규칙은 별도 검토한다.']
    (out / 'evaluation_items.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2))
    context = {'bill': {k: v for k, v in documents['bill'].items() if k == '공종별집계표'},
               'takeoff': documents['takeoff']}
    (out / 'supporting_source_cells.json').write_text(json.dumps(context, ensure_ascii=False, indent=2))
    counts = {k: sum(x['kind'] == k for x in items)
              for k in ['detail', 'subtotal', 'section_total', 'blank_or_auxiliary']}
    lines = ['1차 실험 평가 대상 목록 — 검토 초안', '',
             '범위: 공종별내역서 토공사 A01010, 21~45행',
             '분류: ' + json.dumps(counts, ensure_ascii=False),
             '평가 포함 여부와 대응 정답은 아직 확정하지 않음.', '',
             '행 | 구분 | 항목명 | 규격 | 단위 | 수량 | 대응 검토 위치(전체토공집계표)']
    for x in items:
        lines.append(' | '.join(str(x[k] if x[k] is not None else '') for k in
                     ['row', 'kind', 'name', 'specification', 'unit', 'quantity'])
                     + ' | ' + ', '.join(x['candidate_takeoff_cells']))
    lines += ['', '다음 검토 사항:',
              '1. 세부 9항목의 평가 포함 여부 및 소계·총계의 별도 평가 여부',
              '2. 정수 수량과 소수 수량 사이의 반올림·절사 기준',
              '3. 집계값 대응과 복수 세부 항목 대응의 평가 단위',
              '4. 반입·반출토량의 계산 의존값 및 다짐계수 해석',
              '5. 독립적인 원문 검토를 통한 정답 확정']
    (out / 'evaluation_items.txt').write_text('\n'.join(lines) + '\n')
    print(json.dumps(counts))
    assert counts['detail'] == 9 and len(items) + len(payload['empty_rows']) == end - start
    for entry in manifest:
        assert hashlib.sha256((BASE / entry['file']).read_bytes()).hexdigest() == entry['sha256']


if __name__ == '__main__':
    main()
