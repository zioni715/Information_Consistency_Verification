"""Construction-domain pilot based on a copied schema-to-json extraction core.

Original repository files and input spreadsheets are never modified.
"""
import argparse
import concurrent.futures
import hashlib
import html
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

import openai
import tiktoken
from dotenv import load_dotenv
from openpyxl.utils.cell import coordinate_from_string, column_index_from_string, range_boundaries

from construction_task import ChemTablesItem
from prepare_documents import HERE, dump, numeric

FIELDS = {'value', 'type', 'cell', 'item_name', 'specification', 'unit', 'work_category',
          'cost_component', 'period', 'row_role', 'evidence'}
TYPES = {'Quantity', 'UnitPrice', 'Amount', 'Rate', 'Other'}


def value_text(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


class ConstructionItem(ChemTablesItem):
    """Retain upstream prompt wrapping/recovery state; strengthen output validation."""
    def update_output(self, response):
        self.prompt_response = response
        text = response.strip()
        if not text.startswith('{'):
            text = '{"value": ' + json.dumps(self.get_next_prompt_cell().cell_value) + ', "type":' + text
        self.last_rejections = []
        for line in text.splitlines():
            if not line.strip():
                continue
            if len(self.cell_list_pred) >= len(self.cells_extracted):
                break
            expected = self.get_next_prompt_cell()
            try:
                rec = json.loads(line)
                assert set(rec) == FIELDS, 'wrong schema keys'
                assert all(isinstance(v, str) for k, v in rec.items() if k != 'evidence'), 'non-string field'
                assert rec['type'] in TYPES, 'invalid type'
                assert rec['row_role'] in {'item', 'subtotal', 'total', 'other'}, 'invalid row role'
                assert isinstance(rec['evidence'], dict), 'invalid evidence'
                assert rec['cell'] == expected.cell_index, 'cell order mismatch'
                assert rec['value'] == expected.cell_value, 'source value mismatch'
                # No synthetic Other fallback: invalid output remains a failure.
            except (ValueError, AssertionError, TypeError) as exc:
                self.last_rejections.append({'reason': str(exc), 'line': line})
                break
            self.cell_list_pred.append(rec)


def build_job(sheet, cap):
    targets = [c for r in sheet['rows'] for c in r['cells']
               if c['kind'] not in ('date_serial', 'error', 'boolean') and numeric(c['value'])]
    if not targets:
        return None
    n = len(targets)
    if n > cap:
        a = cap//3
        starts = [0, max(0, n//2-a//2), n-(cap-2*a)]
        ids = sorted(set(list(range(starts[0], a)) + list(range(starts[1], starts[1]+a)) + list(range(starts[2], n))))
        targets = [targets[i] for i in ids]
    coords = [coordinate_from_string(c['cell']) for c in targets]
    target_rows = {r for _, r in coords}
    target_cols = {column_index_from_string(c) for c, _ in coords}
    # Keep header rows, neighboring rows, and nearest preceding text-only rows.
    keep_rows = {r['row'] for r in sheet['rows'][:12]}
    keep_rows |= {r+d for r in target_rows for d in range(-3, 4)}
    text_rows = [r['row'] for r in sheet['rows'] if any(isinstance(c['value'], str) and c['value'].strip() for c in r['cells'])]
    for r in target_rows:
        keep_rows.update([v for v in text_rows if v <= r][-4:])
    keep_cols = set(range(1, 15)) | {c+d for c in target_cols for d in range(-3, 4) if c+d > 0}
    merges = []
    for merge in sheet['merges']:
        c1, r1, c2, r2 = range_boundaries(merge)
        if any(r1 <= r <= r2 for r in keep_rows) and any(c1 <= c <= c2 for c in keep_cols):
            merges.append(merge)
    anchors = {m.split(':')[0] for m in merges}
    context = []
    for row in sheet['rows']:
        cells = [c for c in row['cells'] if c['cell'] in anchors or
                 (row['row'] in keep_rows and column_index_from_string(coordinate_from_string(c['cell'])[0]) in keep_cols)]
        if cells:
            context.append({'row': row['row'], 'cells': cells})
    lines = [f'SOURCE: {sheet["file"]}\nSHEET: {sheet["sheet"]}',
             '아래는 원본에서 선택한 컨텍스트 행/열이다. 생략된 구간을 인접한 행/열로 간주하지 않는다.',
             'MERGES: '+', '.join(merges), '<table>']
    for row in context:
        lines.append('<tr row="'+str(row['row'])+'">'+''.join(
            '<td cell="'+c['cell']+'">'+html.escape(value_text(c['value']))+'</td>' for c in row['cells'])+'</tr>')
    lines.append('</table>')
    lines.append('TARGETS (left-right, top-down): '+json.dumps(
        [{'cell': c['cell'], 'value': value_text(c['value'])} for c in targets], ensure_ascii=False))
    table = '\n'.join(lines)
    return {'id': sheet['id'], 'file': sheet['file'], 'sheet': sheet['sheet'],
            'available_numeric_cells': n, 'context_rows': context,
            'table_processed': table, 'table_raw': table, 'cell_list_gold': [],
            'numeric_cells': [{'cell_value_processed': value_text(c['value']), 'cell_value_raw': c['value'],
                               'cell_index': c['cell'], 'cell_index_num': i} for i, c in enumerate(targets)]}


def run_job(job, args):
    task = ConstructionItem(job['id'], job, str(HERE/'runs'))
    template = (HERE/'construction_template.txt').read_text()
    encoding = tiktoken.get_encoding('cl100k_base')
    out = Path(task.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    error = None
    for _ in range(args.max_passes):
        if len(task.cell_list_pred) == len(task.cells_extracted):
            break
        prompt = task.prompt_wrap(template, encoding, args.max_tokens, 110000)
        pi = task.current_pass_idx
        (out/f'pass_{pi}_prompt.txt').write_text(prompt)
        before = len(task.cell_list_pred)
        try:
            response = None
            for attempt in range(3):
                try:
                    response = openai.ChatCompletion.create(model=args.model, messages=[{'role': 'user', 'content': prompt}],
                        temperature=0, top_p=1, max_tokens=args.max_tokens, request_timeout=120)
                    break
                except (openai.error.RateLimitError, openai.error.ServiceUnavailableError, openai.error.Timeout) as exc:
                    if attempt == 2:
                        raise
                    time.sleep(2**attempt * 3)
            raw = response.choices[0].message.content
            dump(out/f'pass_{pi}_response.json', dict(response))
            (out/f'pass_{pi}_completion.txt').write_text(raw)
            task.update_output(raw)
            task.save_output(args)
            dump(out/f'pass_{pi}_validation.json', {'accepted_before': before,
                 'accepted_after': len(task.cell_list_pred), 'rejections': task.last_rejections})
            task.update_pass_idx()
            if len(task.cell_list_pred) == before:
                task.increment_fail_count()
                if task.fail_count >= 3:
                    error = 'No progress after three passes'
                    break
            else:
                task.reset_fail_count()
        except Exception as exc:
            error = f'{type(exc).__name__}: {exc}'
            dump(out/f'pass_{pi}_error.json', {'error': error})
            break
    records = [{**p, 'source_file': job['file'], 'source_sheet': job['sheet'], 'sheet_id': job['id']}
               for p in task.cell_list_pred]
    with (out/'records.jsonl').open('w') as f:
        for p in records:
            f.write(json.dumps(p, ensure_ascii=False)+'\n')
    result = {'id': job['id'], 'file': job['file'], 'sheet': job['sheet'],
              'target_count': len(task.cells_extracted), 'extracted_count': len(records),
              'available_numeric_cells': job['available_numeric_cells'],
              'complete': len(records) == len(task.cells_extracted), 'error': error}
    dump(out/'status.json', result)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--prepare-only', action='store_true')
    p.add_argument('--sheet', action='append', help='Optional prepared sheet ID; repeatable')
    p.add_argument('--model', default='gpt-4.1-mini-2025-04-14')
    p.add_argument('--cells-per-sheet', type=int, default=24)
    p.add_argument('--max-passes', type=int, default=8)
    p.add_argument('--max-tokens', type=int, default=7000)
    p.add_argument('--workers', type=int, default=6)
    args = p.parse_args()
    assert args.cells_per_sheet >= 3
    load_dotenv(HERE.parent/'.env')
    openai.api_key = os.environ.get('OPENAI_API_KEY')
    jobs, skipped = [], []
    for path in sorted((HERE/'prepared').glob('*.json')):
        if args.sheet and path.stem not in args.sheet:
            continue
        sheet = json.loads(path.read_text())
        job = build_job(sheet, args.cells_per_sheet)
        if job:
            dump(HERE/'jobs'/f'{job["id"]}.json', job)
            jobs.append(job)
        else:
            skipped.append({'id': sheet['id'], 'sheet': sheet['sheet'], 'reason': 'no_numeric_cells'})
    config = {**vars(args), 'jobs': len(jobs), 'targets': sum(len(j['numeric_cells']) for j in jobs), 'skipped': skipped}
    dump(HERE/('pilot_config.json' if args.sheet else 'experiment_config.json'), config)
    print(json.dumps(config, ensure_ascii=False), flush=True)
    if args.prepare_only:
        return
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run_job, job, args) for job in jobs]
        results = [f.result() for f in concurrent.futures.as_completed(futures)]
    dump(HERE/('pilot_status.json' if args.sheet else 'run_status.json'), sorted(results, key=lambda x: x['id']))


if __name__ == '__main__':
    main()
