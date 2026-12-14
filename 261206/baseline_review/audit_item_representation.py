"""Source-grounded cell representation proposal. No gold or API access."""
from collections import Counter
import hashlib,json,re
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
OUT=BASE/'baseline_review/representation_review';OUT.mkdir(exist_ok=True)
p=BASE/'modules/smutf/input/items.json';items=json.loads(p.read_text())
snapshots={x.stem:json.loads(x.read_text()) for x in (BASE/'input/source_snapshots').glob('*.json')}
records=[];mixed=[]
for item in items:
 if len(item['cells'])>1:
  mixed.append({'old_item_id':item['id'],'cells':[c['cell'] for c in item['cells']],'roles':[c.get('work_category') for c in item['cells']]})
 for c in item['cells']:
  snap=snapshots[c['sheet_id']]
  source={z['cell']:z for row in snap['rows'] for z in row['cells']}
  col=re.match(r'[A-Z]+',c['cell']).group()
  headers=[{'cell':f'{col}{r}','text':source[f'{col}{r}']['value']} for r in [2,3]
           if c['sheet_id']=='d02_s001' and f'{col}{r}' in source and source[f'{col}{r}'].get('kind')=='text']
  raw=source.get(c['cell'])
  assert raw is not None
  refs=[]
  for attr,addr in c.get('evidence',{}).items():
   if isinstance(addr,str) and addr in source:
    refs.append({'attribute':attr,'cell':addr,'raw_value':source[addr]['value'],'source_kind':source[addr].get('kind')})
  records.append({'id':item['id']+'__'+c['cell'],'old_item_id':item['id'],
      'source_file':c['source_file'],'sheet':c['source_sheet'],'cell':c['cell'],
      'raw_quantity':raw['value'],'number_format':raw.get('number_format'),
      'extracted_fields':{k:c.get(k) for k in ['item_name','specification','unit','work_category','row_role','cost_component','period']},
      'same_column_header_cells':headers,'evidence_cells':refs,
      'unit_evidence_explicit':any(e['attribute']=='unit' and e['source_kind']=='text' for e in refs),
      'proposal_only':True})
assert len(records)==28 and len({(r['source_file'],r['sheet'],r['cell']) for r in records})==28
(OUT/'cell_items_proposal.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
audit={'status':'source_grounded_proposal_no_model_execution','old_items':22,'source_cells':28,'proposed_cell_items':28,'mixed_groups':mixed,'explicit_text_unit_evidence_cells':sum(r['unit_evidence_explicit'] for r in records),'source_hash':hashlib.sha256(p.read_bytes()).hexdigest(),'gold_files_read':False,'previous_inputs_modified':False,'limitation':'Only 28 already retained cells; does not recover earlier excluded cells or missing reference paths.'}
(OUT/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
lines=['項目 표현 검토 — 원문 셀 분리안','',
 '확인 사실: 기존 22항목은 28개 수량 셀로 구성된다. 6개 항목은 두 수량 역할을 합친 그룹이다.',
 '분리안은 기존 셀별 추출 필드를 복원하고 산출서 동일 열 2·3행 헤더를 원문 좌표와 함께 붙였다.',
 '예: G5 터파기 / I5 되메우기. H10 터파기 / J10 되메우기. 행 이름만으로 역할을 확정하지 않는다.',
 '명칭·단위를 임의 보정하거나 사용자 정답 대응을 넣지 않았다. 숫자 셀을 단위 근거로 인용한 문제도 보존한다.',
 '이 안은 데이터 변환 제안이며 의미 정답 검토 완료를 뜻하지 않는다.',
 '28개 분리 항목에 대해 후보를 재구성하면 기존 117쌍과 평가 단위가 달라진다.',
 '따라서 기존 입력 고정 파일럿의 단일 모듈 비교 결과에 섞지 않는다.',
 '상위에서 제외된 반입·반출과 집계 대표 셀은 복구하지 않았다. 전체 누락 복구안이 아니다.','',
 '출력 감사:',
 'P0/P1 실제 요청의 JSON 텍스트는 정상적으로 직렬화되며 프롬프트에 수량값은 포함하지 않았다.',
 '원시 234응답 모두 stop, response id 중복 없음. 응답 형식 문제의 증거는 없다.',
 '전부 No/Unknown인 원인은 출력만으로 확정할 수 없다. 프롬프트 정의, 정보 부족, 모델 영향을 분리하지 못했다.',
 '기존 긍정 정답만으로 전체 후보 비대응을 판정하지 않는다.','',
 '검토 요청: 직접 대응과 집계 구성 관계를 출력 라벨로 구분할지 사용자 답변 대기.',
 '검토 전에는 이 분리안으로 새 프롬프트를 확정하거나 유료 재실험하지 않는다.']
(OUT/'review_notes.txt').write_text('\n'.join(lines).replace('項目','항목')+'\n')
print(json.dumps({k:audit[k] for k in ['old_items','source_cells','proposed_cell_items','explicit_text_unit_evidence_cells','gold_files_read']},ensure_ascii=False))
