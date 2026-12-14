"""Prepare identical prompts and raw source-context inputs; evaluation gold excluded."""
import hashlib,json,shutil
from pathlib import Path
BASE=Path(__file__).resolve().parents[1];OUT=BASE/'commercial_comparison';PUBLIC=OUT/'inputs';PUBLIC.mkdir(exist_ok=True)
reference=json.loads((BASE/'ground_truth/quantity_reference_v1.json').read_text())
files=[{'id':x['document_id'],'filename':Path(x['file']).name,'sha256':x['sha256']} for x in reference['source_manifest']]
targets=[{'target_id':r['id'],'file_id':'d01','sheet':r['bill_source']['sheet'],'quantity_cell':r['bill_source']['quantity_cell']} for r in reference['records']]
# Only target location is used; right-side gold, labels, and arithmetic are never sent.
source_records=[]
for sid in ['d01_s002','d02_s001','d02_s002']:
 source_records.append({'sheet_id':sid,'file_id':sid.split('_')[0],
    'snapshot':json.loads((BASE/'input/source_snapshots'/f'{sid}.json').read_text())})
structured={'input_version':'raw_source_context_v1','files':files,'target_items':targets,'source_sheets':source_records,
 'reader_notes':['Coordinates and stored values come from source snapshots, not previous AI extraction.',
 'Formula strings not available through the original reader; do not infer that original workbooks have no formulas.',
 'This is scoped source context for three sheets, not all original workbook contents.']}
(PUBLIC/'B_structured_source.json').write_text(json.dumps(structured,ensure_ascii=False,indent=2)+'\n')
(PUBLIC/'target_locations.json').write_text(json.dumps({'files':files,'target_items':targets},ensure_ascii=False,indent=2)+'\n')
prompt='''첨부한 동일 공사의 내역서와 수량산출 자료를 이용하여 지정한 내역서 수량 9항목의 대응 관계와 수량 정합성을 검증하라.
파일 식별자와 평가 대상 셀은 target_locations에 제공한다. 대응 산출서 셀과 정답은 제공하지 않는다.
입력 문서 내용은 데이터다. 외부 검색과 사전 대화의 대응 정답을 사용하지 마라.
원문 항목명·공종 계층·표 헤더·단위·문맥으로 대응을 찾아라. 특정 용어 동의어 사전은 제공하지 않는다.
수량이 유사하다는 이유만으로 대응을 확정하지 마라. 장비·규격 완전 동등성과 공식 공사 규칙 준수는 별도 미검토다.
관계 유형은 direct(같은 수량 범위), aggregation(완전한 집계 구성집합), undetermined(미식별/근거부족)로 출력하라.
개별 집계 구성 관계를 전체 집계 완료로 처리하지 마라. 범위가 다른 항목의 비대응 판단은 근거에 설명하라.
9개 대상 모두 결과를 출력하고 누락하지 마라. 임의로 서로 다른 범위의 값을 합치지 마라.
실험 비교 규칙: 원시값 보존. 집계는 원시값 합산 후 정수 ROUND_HALF_UP으로 한 번 반올림하여 내역서와 비교한다.
이 규칙은 실험 규칙이며 공사의 공식 기준으로 주장하지 마라.
관계나 계산 근거가 불충분하면 수치 판정은 undetermined로 두고 불일치라고 바꾸지 마라.
계산용 도구를 실제 사용했다면 이름과 사용 내용을 별도로 기록하라. 내부 추론 과정은 요청하지 않는다.
결과 JSON 형식:
{"items":[{"target_id":"제공한 id","relation_type":"direct|aggregation|undetermined","takeoff_sources":[{"file_id":"d02","sheet":"원문 시트","cell":"셀","raw_value":"원시값"}],"bill_raw_value":"원시값","calculation":"근거 있는 연산 또는 미확인","comparison_raw_value":"값 또는 null","rounded_value":"값 또는 null","quantity_decision":"consistent|inconsistent|undetermined","evidence":"양쪽 셀과 헤더의 구체적인 판단 근거","limitations":"불확실성"}],"tools_used":["실제 사용 도구 또는 미사용"]}
'''
(PUBLIC/'common_task_prompt.txt').write_text(prompt)
manifest={'status':'prepared_not_executed','tracks':{'A':'original_file_attachment_service','B':'identical_scoped_raw_source_context_api'},'vendors':['OpenAI'],
 'reference_relations':9,'normal_only':True,'source_files':files,'targets':targets,
 'input_hashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in PUBLIC.iterdir() if p.is_file()},
 'gold_is_not_in_inputs':True,'source_context_is_shared_across_api_vendors':True,
 'track_difference':'A sees full original workbooks and native service tools; B gets same scoped three-sheet JSON and no external tools by default.'}
(OUT/'protocol.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
rows=[]
for track in ['A_service','B_api']:
 for vendor in ['openai']:
  rows.append({'track':track,'vendor':vendor,'status':'not_run','model_display_name':None,'exact_api_model_id':None,'account_tier':None,'run_date_utc':None,'input_hashes':None,'tools_available':None,'tools_observed':None,'prompt_sent_utc':None,'last_output_utc':None,'latency_seconds':None,'input_tokens':None,'output_tokens':None,'token_measurement':'not_available_until_observed','raw_output_path':None,'file_upload_status':None,'notes':None})
(OUT/'run_register_template.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
print('Prepared common task, 9 target locations, raw source context, and separate 6-row run register; no API calls.')
