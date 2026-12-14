"""Run copied Sudowoodo SSL and blocking on the previous module's outputs."""
import os
os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
import argparse
import hashlib
import itertools
import json
import math
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE/'source'))
import numpy as np
import torch
from torch.utils.data import DataLoader
from transformers import AdamW, get_linear_schedule_with_warmup
from selfsl.bt_dataset import BTDataset
from selfsl.barlow_twins_simclr import BarlowTwinsSimCLR, selfsl_step
from selfsl.block import encode_all
from selfsl.utils import blocked_matmul
from prepare_input import dump


def candidates(items, vectors, out):
    out.mkdir(parents=True, exist_ok=True)
    documents = defaultdict(list)
    for i, item in enumerate(items):
        documents[item['document_id']].append(i)
    rows, metrics = [], []
    for da, db in itertools.combinations(sorted(documents), 2):
        ia, ib = documents[da], documents[db]
        pairs = blocked_matmul(vectors[ia], vectors[ib], k=20, batch_size=512)
        by_right = defaultdict(list)
        for a,b,score in pairs:
            by_right[b].append((float(score), ia[a]))
        same_project_group = items[ia[0]]['document_group'] == items[ib[0]]['document_group']
        for b, values in by_right.items():
            for rank, (score, a) in enumerate(sorted(values, key=lambda x: (-x[0], x[1])), 1):
                rows.append({'left_id': items[a]['id'], 'right_id': items[ib[b]]['id'],
                             'left_document': da, 'right_document': db, 'rank_for_right': rank,
                             'cosine_similarity': score, 'same_document_group': same_project_group,
                             'left_has_upstream_issues': bool(items[a]['upstream_issues']),
                             'right_has_upstream_issues': bool(items[ib[b]]['upstream_issues'])})
        for k in [1,5,10,20]:
            count = min(k,len(ia))*len(ib)
            metrics.append({'left_document': da, 'right_document': db, 'k': k,
                            'cartesian_pairs': len(ia)*len(ib), 'candidate_pairs': count,
                            'reduction_ratio': 1-count/(len(ia)*len(ib)),
                            'same_document_group': same_project_group})
    with (out/'candidates.jsonl').open('w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False)+'\n')
    # Exact extracted name+spec anchors diagnose retrieval only, not entity truth.
    anchors = set()
    for da, db in itertools.combinations(sorted(documents), 2):
        for a in documents[da]:
            for b in documents[db]:
                x,y = items[a],items[b]
                fx,fy = x['features'],y['features']
                if x['document_group'] != y['document_group'] or fx['specification']=='xx' or fy['specification']=='xx':
                    continue
                canon = lambda s: ''.join(s.split()).lower()
                if canon(fx['item_name']) == canon(fy['item_name']) and canon(fx['specification']) == canon(fy['specification']):
                    anchors.add((x['id'], y['id']))
    stats = []
    for k in [1,5,10,20]:
        pairs = {(r['left_id'], r['right_id']) for r in rows if r['rank_for_right']<=k}
        full = sum(m['cartesian_pairs'] for m in metrics if m['k']==k)
        stats.append({'k': k, 'candidates': len(pairs), 'cartesian_pairs': full,
                      'reduction_ratio': 1-len(pairs)/full, 'exact_text_anchors': len(anchors),
                      'retrieved_anchors': len(pairs & anchors),
                      'anchor_retrieval_fraction': len(pairs & anchors)/len(anchors) if anchors else None})
    dump(out/'metrics.json', {'summary': stats, 'by_document_pair': metrics,
                            'note': 'Exact-text anchors are not gold entity matches. Scores are cosine similarity, not probabilities.'})
    dump(out/'exact_text_anchors.json', sorted(anchors))
    lookup = {i['id']:i for i in items}
    with (out/'review_top3.jsonl').open('w', encoding='utf-8') as f:
        for r in rows:
            if r['rank_for_right']<=3:
                f.write(json.dumps({**r, 'left_features': lookup[r['left_id']]['features'],
                                    'right_features': lookup[r['right_id']]['features'],
                                    'review_label': None}, ensure_ascii=False)+'\n')
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', choices=['distilbert','distilbert_multilingual'], required=True)
    parser.add_argument('--seed', type=int, default=0)
    args = parser.parse_args()
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    torch.set_num_threads(4)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.use_deterministic_algorithms(True)
    assert torch.cuda.is_available(), 'Expected available RTX 3090'
    model_path = str(HERE/'models'/args.model)
    hp = argparse.Namespace(task_type='em', projector='4096', batch_size=64, max_len=128,
          lr=5e-5, n_ssl_epochs=5, ssl_method='barlow_twins', da='del', fp16=False,
          cutoff_ratio=0.05, scale_loss=1.0/256, lambd=3.9e-3, alpha_bt=0.001,
          lm=model_path, lm_only=False, k=20, threshold=None, seed=args.seed)
    items = json.loads((HERE/'items.json').read_text())
    train = BTDataset(str(HERE/'train_unique.txt'), lm=model_path, max_len=128, da='del')
    all_items = BTDataset(str(HERE/'train_no_label.txt'), lm=model_path, max_len=128, da='del')
    tokenizer = train.tokenizer
    ids = [tokenizer.encode(t, add_special_tokens=False) for t in train.instances]
    field_ids = [tokenizer.encode(i['features']['item_name']+' '+i['features']['specification'], add_special_tokens=False) for i in items]
    audit = {'training_texts': len(train), 'tokens': sum(map(len,ids)),
             'unknown_tokens': sum(t==tokenizer.unk_token_id for seq in ids for t in seq),
             'item_name_spec_tokens': sum(map(len,field_ids)),
             'item_name_spec_unknown_tokens': sum(t==tokenizer.unk_token_id for seq in field_ids for t in seq),
             'texts_over_max_length': sum(len(seq)+2>hp.max_len for seq in ids),
             'unique_token_sequences': len({tuple(seq[:126]) for seq in ids})}
    dump(HERE/'results'/args.model/'tokenization.json', audit)
    dump(HERE/'results'/args.model/'config.json', {**vars(hp), 'model_alias': args.model,
         'python': sys.version, 'torch': torch.__version__, 'gpu': torch.cuda.get_device_name(0)})
    model = BarlowTwinsSimCLR(hp, device='cuda', lm=model_path).cuda()
    def evaluate(stage):
        model.eval()  # explicit deterministic inference; upstream CLI omits this
        # Upstream encode_all consumes augmentation RNG even when only x is used.
        state = random.getstate()
        vectors = np.asarray(encode_all(all_items, model, hp))
        random.setstate(state)
        assert np.isfinite(vectors).all()
        out = HERE/'results'/args.model/stage
        out.mkdir(parents=True, exist_ok=True)
        np.save(out/'embeddings.npy', vectors)
        metrics = candidates(items, vectors, out)
        print(json.dumps({'stage':stage, 'metrics':metrics}, ensure_ascii=False), flush=True)
    evaluate('pretrained')
    loader = DataLoader(train, batch_size=64, shuffle=True, num_workers=0, collate_fn=train.pad)
    assert len(train)%64 != 1, 'BatchNorm requires at least two rows in the last batch'
    optimizer = AdamW(model.parameters(), lr=hp.lr)
    scheduler = get_linear_schedule_with_warmup(optimizer, num_warmup_steps=0,
                                               num_training_steps=len(loader)*hp.n_ssl_epochs)
    losses, epochs = [], []
    def monitor(module, inputs, output):
        if inputs[0] == 1:
            val = float(output.detach().cpu())
            assert math.isfinite(val), 'Nonfinite training loss'
            losses.append(val)
    handle = model.register_forward_hook(monitor)
    for epoch in range(1,hp.n_ssl_epochs+1):
        start = time.time()
        model.train()
        before = len(losses)
        selfsl_step(loader, None, model, optimizer, scheduler, hp)
        record = {'epoch':epoch, 'steps':len(losses)-before,
                  'mean_loss':float(np.mean(losses[before:])), 'seconds':time.time()-start}
        epochs.append(record)
        dump(HERE/'results'/args.model/'training.json', {'epochs':epochs, 'step_losses':losses})
        print(json.dumps(record), flush=True)
    handle.remove()
    torch.save({'model':model.state_dict(), 'optimizer':optimizer.state_dict(), 'scheduler':scheduler.state_dict(),
                'config':vars(hp), 'epoch':5, 'random_state':random.getstate(),
                'numpy_state':np.random.get_state(), 'torch_rng_state':torch.get_rng_state(),
                'cuda_rng_state':torch.cuda.get_rng_state_all()}, HERE/'results'/args.model/'ssl.pt')
    evaluate('ssl')
    digest = hashlib.sha256()
    with (HERE/'results'/args.model/'ssl.pt').open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            digest.update(block)
    dump(HERE/'results'/args.model/'complete.json', {'complete':True,'epochs':5,'optimizer_steps':len(losses),
        'model_checkpoint_sha256':digest.hexdigest()})


if __name__ == '__main__':
    main()
