"""Run legacy grouping, then attach project identity from the source manifest.

The old adapter derives project from the second path component. That is a
filename after copying the two documents into 261206/Documents. Only this
packaging metadata is normalized; model text, cells and predictions are unchanged.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE / 'modules/sudowoodo'


def main():
    subprocess.run([sys.executable, str(ROOT / 'prepare_input.py')], check=True)
    audit = json.loads((BASE / 'input/preparation_audit.json').read_text())
    # Both source workbooks are the user-selected Documents_1 project.
    files = {x['file'] for x in audit['source_files']}
    items = json.loads((ROOT / 'items.json').read_text())
    before = {i['id']: i['document_group'] for i in items}
    texts = [i['text'] for i in items]
    for item in items:
        assert item['source_file'] in files
        item['document_group'] = 'Documents_1'
    assert texts == [i['text'] for i in items]
    (ROOT / 'items.json').write_text(json.dumps(items, ensure_ascii=False, indent=2))
    record = {'reason': '경로 두 번째 요소가 프로젝트 폴더에서 파일명으로 변경된 복사 경로 호환 문제',
              'field_changed': 'document_group', 'after': 'Documents_1', 'before': before,
              'model_text_changed': False, 'excluded_cells_changed': False,
              'items_sha256': hashlib.sha256((ROOT / 'items.json').read_bytes()).hexdigest()}
    (BASE / 'protocol/project_identity_adapter.json').write_text(json.dumps(record, ensure_ascii=False, indent=2))
    print('프로젝트 메타데이터 정규화 완료. 텍스트·셀·제외 규칙 변경 없음.')


if __name__ == '__main__':
    main()
