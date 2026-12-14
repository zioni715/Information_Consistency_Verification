"""Connect unchanged PALADIN constraints to the frozen source-scoped run.

Legacy heuristic scope is audited, not substituted for the user-reviewed
document range. No gold relations, labels or reconstructed formulas are read.
"""
import hashlib
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
P = BASE / 'modules/paladin'
sys.path.insert(0, str(P))
from prepare_experiment import scope, operations


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2))


def jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))


def main():
    prepared = json.loads((BASE / 'input/preparation_audit.json').read_text())
    files = {m['file'] for m in prepared['source_files']}
    items = json.loads((BASE / 'modules/smutf/input/items.json').read_text())
    assert all(i['source_file'] in files for i in items)
    legacy, current = [], []
    for i in items:
        decision, reason, ops = scope(i)
        legacy.append({'item_id': i['id'], 'decision': decision, 'reason': reason, 'operations': ops})
        current.append({'item_id': i['id'], 'decision': 'included',
                        'reason': 'frozen_source_scope',
                        'operations': operations(i['features']['item_name'])})
    ids = {i['id'] for i in items}
    old_ids = {r['item_id'] for r in legacy if r['decision'] == 'included'}
    stats = {}
    for alias in ['distilbert', 'distilbert_multilingual']:
        src = BASE / 'modules/smutf/results' / alias / 'provisional_matches.jsonl'
        pairs = [json.loads(s) for s in src.read_text().splitlines()]
        assert all(p['left_id'] in ids and p['right_id'] in ids for p in pairs)
        target = P / 'input' / alias
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target / 'provisional_matches.jsonl')
        jsonl(target / 'earthwork_pairs.jsonl', pairs)
        stats[alias] = {'upstream_pairs': len(pairs), 'source_scoped_pairs': len(pairs),
                        'legacy_heuristic_pairs': sum(p['left_id'] in old_ids and p['right_id'] in old_ids for p in pairs)}
    for p in sorted((BASE / 'input/source_snapshots').glob('*.json')):
        s = json.loads(p.read_text())
        s.update(id=p.stem, document_id=p.stem.split('_')[0])
        save(P / 'input/prepared' / p.name, s)
    save(P / 'input/earthwork_items.json', items)
    jsonl(P / 'scope_audit.jsonl', current)
    jsonl(P / 'legacy_scope_audit.jsonl', legacy)
    save(P / 'scope_summary.json', {
        'scope': '사용자 확정 토공 범위와 계산 문맥. 건축 기여값 포함. 추출·매칭 출력은 수정하지 않음.',
        'items': len(items), 'decisions': dict(Counter(r['decision'] for r in current)),
        'legacy_scope_decisions': dict(Counter(r['decision'] for r in legacy)), 'pairs': stats,
        'constraint_policy': '기존 PALADIN 작업 의미·역할·단위·메타데이터·기간·허용오차·수식 조건 유지',
        'quantity_rule_note': '정수 반올림은 평가 정답의 비교 규칙. 기존 near 함수는 수정하지 않음.',
        'gold_injected': False})
    manifest = [{'file': str(p.relative_to(BASE)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                for p in sorted((P / 'input').rglob('*')) if p.is_file()]
    save(BASE / 'protocol/verification_input_manifest.json', manifest)
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
