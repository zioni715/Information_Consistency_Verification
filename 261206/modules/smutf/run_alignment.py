"""Apply copied SMUTF hybrid features directly to Sudowoodo item pairs.
No DataFrame transposition, new candidates, item-label training, or numeric checking.
"""
import json, random, time, warnings
from collections import defaultdict
from pathlib import Path
import numpy as np
import torch, xgboost as xgb
from source import init, self_features as sf, relation_features as rf
from generate_tags import profile
P=Path(__file__).resolve().parent
random.seed(200); np.random.seed(200); torch.manual_seed(200)
torch.set_num_threads(4)
def dump(path,value): path.write_text(json.dumps(value,ensure_ascii=False,indent=2))
def jaccard(a,b):
    a,b=set(a),set(b)
    return len(a&b)/len(a|b) if a|b else 0.0
def ensemble(features,folder):
    scores=[]; votes=[]; thresholds=[]
    for n in range(16):
        bst=xgb.Booster(); bst.load_model(folder/f'{n}.model'); bst.set_param({'nthread':4})
        assert bst.num_features()==features.shape[1],(folder,bst.num_features(),features.shape)
        t=float((folder/f'{n}.threshold').read_text()); thresholds.append(t)
        matrix=xgb.DMatrix(features,feature_names=bst.feature_names,nthread=4)
        pred=bst.predict(matrix); assert np.isfinite(pred).all()
        scores.append(pred); votes.append(pred>t)
    return np.mean(scores,axis=0),np.mean(votes,axis=0),thresholds
if __name__=='__main__':
    t0=time.time(); out=P/'results'; out.mkdir(exist_ok=True)
    items=json.loads((P/'input/items.json').read_text()); byid={x['id']:x for x in items}
    # Item name replaces the column-name role. Semantic fields replace value samples.
    names={x['id']:rf.preprocess_text(str(x['features'].get('item_name','')).strip() or '[missing item name]') for x in items}
    values={x['id']:[f'{k}: {v}' for k,v in profile(x).items()] or ['missing item metadata'] for x in items}
    strings=sorted(set(names.values())|{s for vs in values.values() for s in vs})
    encoded=init.model.encode(strings,batch_size=32,show_progress_bar=True,convert_to_numpy=True)
    assert encoded.shape==(len(strings),768) and np.isfinite(encoded).all()
    cache=dict(zip(strings,encoded))
    class CachedEncoder:
        def encode(self,text): return cache[text]
    sf.model=CachedEncoder()
    own={x['id']:sf.extract_features(values[x['id']]) for x in items}
    assert all(v.shape==(792,) and np.isfinite(v).all() for v in own.values())
    np.savez_compressed(out/'item_features.npz',ids=np.array(list(own)),features=np.array(list(own.values())))
    print('item feature extraction complete',flush=True)
    while not (P/'tags/item_tags.json').exists():
        if time.time()-t0>1800: raise TimeoutError('Tag cache did not complete within 30 minutes; inspect tag_generation.log')
        print('waiting for complete tag cache',flush=True); time.sleep(30)
    tags=json.loads((P/'tags/item_tags.json').read_text())
    dump(out/'item_profiles.json',{i:{'name':names[i],'values':values[i],'tag':tags[i]} for i in own})
    candidate_sets={name:[json.loads(s) for s in (P/'input'/name/'candidates.jsonl').read_text().splitlines()] for name in ['distilbert','distilbert_multilingual']}
    pairs=sorted({(p['left_id'],p['right_id']) for ps in candidate_sets.values() for p in ps}); index={p:n for n,p in enumerate(pairs)}
    feature_path=out/'pair_features.npy'
    features=np.zeros((len(pairs),32),dtype=np.float32)
    relation_cache={}
    for n,(a,b) in enumerate(pairs):
        fa,fb=own[a],own[b]; diff=np.abs(fa[:24]-fb[:24])/(fa[:24]+fb[:24]+1e-8)
        nk=(names[a],names[b])
        if nk not in relation_cache: relation_cache[nk]=rf.get_colnames_features(*nk,cache)
        ta,tb=tags[a],tags[b]
        tf=[rf.bleu([ta['tagname']],tb['tagname'],smoothing_function=rf.smoothie),jaccard(ta['attributes'],tb['attributes'])]
        features[n]=np.concatenate([diff,relation_cache[nk],rf.get_instance_similarity(fa[-768:],fb[-768:]),tf])
        if n%10000==0: print('pair features',n,'/',len(pairs),flush=True)
    np.save(feature_path,features); dump(out/'pair_ids.json',pairs)
    assert features.shape==(len(pairs),32) and np.isfinite(features).all()
    bs,bv,bt=ensemble(features[:,:30],P/'models/xgboost')
    hs,hv,ht=ensemble(features,P/'models/hxl_xgboost')
    # Exact tag ablation uses the SAME 32-feature classifiers (zero tag features).
    ablated=features.copy(); ablated[:,-2:]=0
    az,av,_=ensemble(ablated,P/'models/hxl_xgboost')
    summary=dict(items=len(items),unique_candidate_pairs=len(pairs),feature_dimensions={'base':30,'with_tags':32},thresholds={'base':bt,'with_tags':ht},datasets={})
    for name,ps in candidate_sets.items():
        dest=out/name; dest.mkdir(exist_ok=True); rows=[]; grouped=defaultdict(list)
        for p in ps:
            n=index[(p['left_id'],p['right_id'])]
            row=dict(p,smutf_base_score=float(bs[n]),smutf_base_vote_fraction=float(bv[n]),smutf_base_match=bool(bv[n]>.5),smutf_tag_score=float(hs[n]),smutf_tag_vote_fraction=float(hv[n]),smutf_provisional_match=bool(hv[n]>.5),smutf_tag_zeroed_score=float(az[n]),smutf_tag_zeroed_match=bool(av[n]>.5))
            rows.append(row); grouped[(p['left_document'],p['right_id'])].append(row)
        for group in grouped.values():
            group.sort(key=lambda x:(-x['smutf_tag_score'],x['left_id']))
            for rank,r in enumerate(group,1): r['smutf_rank_for_right']=rank
        for fname,selected in [('scored_pairs.jsonl',rows),('provisional_matches.jsonl',[r for r in rows if r['smutf_provisional_match']])]:
            with (dest/fname).open('w') as f:
                for r in selected: f.write(json.dumps(r,ensure_ascii=False)+'\n')
        review=[]
        for key,group in sorted(grouped.items()):
            r=dict(group[0]); r['score_margin_to_second']=group[0]['smutf_tag_score']-group[1]['smutf_tag_score'] if len(group)>1 else None
            r['left_item']=byid[r['left_id']]; r['right_item']=byid[r['right_id']]; review.append(r)
        with (dest/'top1_review.jsonl').open('w') as f:
            for r in review:f.write(json.dumps(r,ensure_ascii=False)+'\n')
        counts={key:sum(r[key] for r in rows) for key in ['smutf_base_match','smutf_provisional_match','smutf_tag_zeroed_match']}
        counts.update(candidates=len(rows),retrieval_groups=len(grouped),tag_changes_vs_zeroed=sum(r['smutf_provisional_match']!=r['smutf_tag_zeroed_match'] for r in rows),top1_changed_from_sudowoodo=sum(r['rank_for_right']!=1 for r in review),accepted_with_upstream_issues=sum(r['smutf_provisional_match'] and (r['left_has_upstream_issues'] or r['right_has_upstream_issues']) for r in rows),tag_score_quantiles=np.quantile([r['smutf_tag_score'] for r in rows],[0,.25,.5,.75,.9,.99,1]).tolist())
        summary['datasets'][name]=counts
    summary['elapsed_seconds']=time.time()-t0
    summary['status']='completed_transfer_inference_no_gold_labels'
    dump(out/'summary.json',summary); print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
