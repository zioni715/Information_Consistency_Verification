"""Rebuild candidate metadata from identical embeddings after path normalization."""
import json
import shutil
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE / 'modules/sudowoodo'
sys.path.insert(0, str(ROOT))
import numpy as np
from run_experiment import candidates


def main():
    items = json.loads((ROOT / 'items.json').read_text())
    checks = []
    for stage in ['pretrained', 'ssl']:
        folder = ROOT / 'results/distilbert' / stage
        if not (folder / 'embeddings.npy').exists():
            continue
        before = [json.loads(s) for s in (folder / 'candidates.jsonl').read_text().splitlines()]
        archive = BASE / 'logs/candidate_metadata_before_project_fix/distilbert' / stage
        archive.mkdir(parents=True, exist_ok=True)
        for name in ['candidates.jsonl', 'metrics.json', 'exact_text_anchors.json', 'review_top3.jsonl']:
            if (archive / name).exists():
                raise RuntimeError('Correction already archived; do not overwrite provenance.')
            shutil.copy2(folder / name, archive / name)
        candidates(items, np.load(folder / 'embeddings.npy'), folder)
        after = [json.loads(s) for s in (folder / 'candidates.jsonl').read_text().splitlines()]
        keys = ['left_id', 'right_id', 'rank_for_right', 'cosine_similarity']
        assert [[p[k] for k in keys] for p in before] == [[p[k] for k in keys] for p in after]
        checks.append({'stage': stage, 'pairs': len(after), 'scores_ranks_and_ids_unchanged': True})
    (BASE / 'protocol/candidate_metadata_correction.json').write_text(json.dumps(checks, indent=2))
    print(checks)


if __name__ == '__main__':
    main()
