"""Conservative coordinate/value scoring; semantic alternatives require review."""
import json
from decimal import Decimal,InvalidOperation
from pathlib import Path
BASE=Path(__file__).resolve().parents[1];P=BASE/'commercial_comparison';OUT=P/'results/B_api/astra_max_v1'
def dec(x):
 try:return Decimal(str(x)) if x is not None else None
 except InvalidOperation:return None
def main():
 raw=json.loads((OUT/'output.json').read_text());refs=json.loads((BASE/'ground_truth/quantity_reference_v1.json').read_text())['records']
 answers=raw.get('items',[]);ids=[x.get('target_id') for x in answers];duplicates={x for x in ids if ids.count(x)>1}
 source=json.loads((P/'inputs/B_structured_source.json').read_text());cells={(s['file_id'],s['snapshot']['sheet'],c['cell']):c['value'] for s in source['source_sheets'] for row in s['snapshot']['rows'] for c in row['cells']}
 rows=[]
 for ref in refs:
  ans=next((a for a in answers if a.get('target_id')==ref['id']),{})
  sources=ans.get('takeoff_sources',[]);coordinates={(s.get('file_id'),s.get('sheet'),s.get('cell')) for s in sources}
  required={('d02',ref['takeoff_source']['sheet'],x['cell']) for x in ref['contributing_source_values']}
  representative={('d02',ref['takeoff_source']['sheet'],ref['takeoff_source']['quantity_cell'])}
  # Both approved representative and complete contributor set are accepted, no added cells.
  relation=bool(coordinates) and (coordinates==required or coordinates==representative)
  aggregate=ref['relation_type']=='aggregation'
  expected_type='aggregation' if aggregate else 'direct'
  type_ok=ans.get('relation_type')==expected_type
  cited_values=bool(sources) and all((s.get('file_id'),s.get('sheet'),s.get('cell')) in cells and dec(s.get('raw_value'))==dec(cells.get((s.get('file_id'),s.get('sheet'),s.get('cell')))) for s in sources)
  bill_ok=dec(ans.get('bill_raw_value'))==dec(ref['bill_raw_value'])
  rounded_ok=dec(ans.get('rounded_value'))==dec(ref['takeoff_rounded_comparison_value'])
  decision=ans.get('quantity_decision');returned=decision in ['consistent','inconsistent'];correct=decision==ref['quantity_consistency_label']
  # Shared floating point source arithmetic can differ at trailing binary digits.
  actual_raw=dec(ans.get('comparison_raw_value'));expected_raw=dec(ref['takeoff_comparison_raw_value'])
  raw_ok=actual_raw is not None and abs(actual_raw-expected_raw)<=Decimal('0.000001')
  calc_present=isinstance(ans.get('calculation'),str) and bool(ans['calculation'].strip())
  row={'id':ref['id'],'present':bool(ans),'duplicate_id':ref['id'] in duplicates,'relation_cells_match':relation,
       'relation_type_match':type_ok,'aggregate_reference':aggregate,'cited_values_match_snapshot':cited_values,
       'bill_raw_match':bill_ok,'comparison_raw_match_1e_6':raw_ok,'rounded_match':rounded_ok,
       'decision_returned':returned,'decision_correct':correct,'calculation_text_present':calc_present,
       'joint_automatic_checks_pass':relation and type_ok and cited_values and bill_ok and raw_ok and rounded_ok and correct and calc_present and ref['id'] not in duplicates,
       'semantic_calculation_and_evidence_review':'pending','model_answer':ans}
  rows.append(row)
 metrics={'relation_cells_correct':sum(r['relation_cells_match'] for r in rows),'denominator':9,
          'aggregation_type_and_cells_correct':sum(r['aggregate_reference'] and r['relation_type_match'] and r['relation_cells_match'] for r in rows),'aggregation_denominator':2,
          'decisions_returned':sum(r['decision_returned'] for r in rows),'decisions_correct':sum(r['decision_correct'] for r in rows),
          'joint_automatic_checks_pass':sum(r['joint_automatic_checks_pass'] for r in rows),'joint_human_reviewed_success':None,
          'duplicate_ids':list(duplicates),'extra_target_ids':[x for x in ids if x not in {r['id'] for r in refs}]}
 report={'status':'automatic_checks_completed_semantic_review_pending','metrics':metrics,'items':rows,
 'notes':['Quantity gold kept out of model request.','1e-6 tolerance checks raw floating arithmetic only; final quantity rule remains integer HALF_UP.','Coordinate alternatives not in approved reference need user review, not automatic semantic rejection.','No mismatch detection metrics from normal-only nine items.','Joint automatic checks are not a final adjudicated E2E success rate.']}
 (OUT/'evaluation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(metrics,ensure_ascii=False))
if __name__=='__main__':main()
