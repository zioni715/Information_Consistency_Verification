"""Four-label structured pilot; reuses audited transport without modifying v1."""
import importlib.util
import json
from pathlib import Path

PATH=Path(__file__).resolve()
spec=importlib.util.spec_from_file_location('transport',PATH.with_name('run_matchgpt_pilot.py'))
t=importlib.util.module_from_spec(spec);spec.loader.exec_module(t)
PILOT=PATH.parent/'relation_v2'
CONDITION='source_cell_four_label'
LABELS=['direct','aggregate_component','non_correspondence','undetermined']


def parse_result(text, condition, finish_reason):
    if finish_reason!='stop':
        return {'status':'truncated' if finish_reason=='length' else 'non_stop_finish','label':None}
    try:
        obj=json.loads(text)
        assert type(obj)==dict and set(obj)=={'label','evidence_ids','reason'}
        assert obj['label'] in LABELS
        assert type(obj['evidence_ids'])==list and all(type(x)==str for x in obj['evidence_ids'])
        assert len(set(obj['evidence_ids']))==len(obj['evidence_ids'])
        assert type(obj['reason'])==str and obj['reason'].strip()
        # condition contains ids for pair-specific evidence checking.
        allowed=set(condition.split('|')[1:])
        assert set(obj['evidence_ids'])<=allowed
        if obj['label']!='undetermined':assert set(obj['evidence_ids'])==allowed
    except (ValueError,TypeError,AssertionError):
        return {'status':'invalid','label':None}
    return {'status':'abstained' if obj['label']=='undetermined' else 'valid',**obj,
            'grounding_review':'not_independently_reviewed'}


def load_inputs():
    contract=(PILOT/'contract.json').read_bytes()
    requests=(PILOT/'requests.jsonl').read_bytes()
    cfg=json.loads(contract)
    source=PATH.parent/'representation_review/cell_items_proposal.json'
    if t.digest(source.read_bytes())!=cfg['source_sha256']:raise RuntimeError('Source changed')
    rows=[json.loads(x) for x in requests.splitlines() if x.strip()]
    assert len(rows)==cfg['pairs']==171
    assert len({r['pair_id'] for r in rows})==171
    # Transport uses condition as folder and parser context; ids contain no path separators.
    for r in rows:
        for iid in [r['left_id'],r['right_id']]:assert '/' not in iid and '|' not in iid
        r['condition']=CONDITION+'|'+r['left_id']+'|'+r['right_id']
    cfg['max_output_tokens']=cfg['max_output_tokens_proposal']
    identity={'contract_sha256':t.digest(contract),'requests_sha256':t.digest(requests),
              'runner_sha256':t.digest(PATH.read_bytes()),'transport_sha256':t.digest(Path(t.__file__).read_bytes())}
    return cfg,rows,identity


def payload(cfg,row):
    schema={'type':'object','properties':{'label':{'type':'string','enum':LABELS},
        'evidence_ids':{'type':'array','items':{'type':'string','enum':[row['left_id'],row['right_id']]}},
        'reason':{'type':'string'}},'required':['label','evidence_ids','reason'],'additionalProperties':False}
    return {'model':cfg['model_proposal'],'temperature':cfg['temperature'],'max_tokens':cfg['max_output_tokens'],
        'messages':[{'role':'user','content':row['prompt']}],
        'response_format':{'type':'json_schema','json_schema':{'name':'quantity_relation','strict':True,'schema':schema}}}


if __name__=='__main__':
    t.PILOT=PILOT;t.load_inputs=load_inputs;t.payload=payload;t.parse_label=parse_result
    t.main()
