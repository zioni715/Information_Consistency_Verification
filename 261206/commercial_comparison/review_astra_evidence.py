"""Recheck source anchors/arithmetic and create conservative agent evidence review."""
from pathlib import Path
from decimal import Decimal,ROUND_HALF_UP
import json,hashlib
B=Path(__file__).resolve().parents[1];P=B/'commercial_comparison';O=P/'results/B_api/astra_max_v1'
def norm(v):return ''.join(str(v).split()).replace('..','').replace('.','')
snaps={p.stem:json.loads(p.read_text()) for p in (B/'input/source_snapshots').glob('*.json')}
cells={sid:{c['cell']:c['value'] for row in s['rows'] for c in row['cells']} for sid,s in snaps.items()}
a=json.loads((O/'output.json').read_text())['items'];gold=json.loads((B/'ground_truth/quantity_reference_v1.json').read_text())['records']
# Exact source anchors supporting the claims, not an automatic natural-language truth score.
anchors={23:[('d01_s002','A22','성토'),('d01_s002','B23','노상'),('d02_s001','B2','성토'),('d02_s001','C3','노상'),('d02_s002','E3','노상')],24:[('d01_s002','B24','노체'),('d02_s001','D3','노체'),('d02_s002','G3','노체')],26:[('d01_s002','A25','절토'),('d02_s001','E2','절토'),('d02_s001','E3','토사')],28:[('d01_s002','B28','기계90%, 인력10%'),('d02_s001','G2','터파기'),('d02_s001','G3','기계90%+인력10%')],29:[('d01_s002','B29','기계100%'),('d02_s001','A10','건축터파기'),('d02_s001','H3','기계100%')],31:[('d01_s002','A30','되메우기'),('d02_s001','I2','되메우기'),('d02_s001','I3','기계90%+인력10%')],32:[('d01_s002','B32','래머 80KG'),('d02_s001','J3','기계100%'),('d02_s001','I2','되메우기')],34:[('d01_s002','A33','반입 및 반출토'),('d02_s001','A15','■ 반출토량'),('d02_s001','B16','터파기-구조물 되메우기')],35:[('d02_s001','A17','■ 반입토량'),('d02_s001','B18','(비다짐+(노상+노체+건축 되메우기) / 다짐계수(0.875))  =')]}
rows=[]
for g in gold:
 answer=next(x for x in a if x['target_id']==g['id']);r=int(g['bill_source']['quantity_cell'][1:]);checks=[]
 for sid,coord,expected in anchors[r]:
  actual=cells[sid].get(coord);passed=norm(expected) in norm(actual)
  assert passed,(sid,coord,actual,expected)
  checks.append({'sheet_id':sid,'cell':coord,'source_value':actual,'expected_claim_anchor':expected,'matched':passed})
 vals=[Decimal(str(cells['d02_s001'][s['cell']])) for s in answer['takeoff_sources']]
 calc=sum(vals,Decimal(0));rounded=calc.quantize(Decimal(1),rounding=ROUND_HALF_UP)
 assert rounded==Decimal(g['bill_raw_value'])
 note='原文位置・ヘッダ・値と対応範囲を照合。'.replace('原文位置・ヘッダ・値と対応範囲を照合。','원문 위치·헤더·값 및 사용자 검토 수량 범위와 대조.')
 if r==28:note='정답 구성G5:G9와 합산은 일치. G4 제외를0수량으로 설명한 부분은 범위 근거로 불충분; 사용자 확정 공종 범위 근거로만 인정.'
 if r==32:note='행명 건축터파기와 J열 되메우기 헤더를 구분. 래머80KG와 기계100%의 규격 동등성은 미확정으로 유지.'
 if r in [34,35]:note='프로젝트 한정으로 사용자가 검토한 수량 대응 유지. 일반 동의어·공식 수량 기준·운반거리 동등성으로 확대하지 않음.'
 rows.append({'target_id':g['id'],'source_anchor_checks':checks,'recomputed_sum':str(calc),'recomputed_rounded':str(rounded),'rounding_matches':True,
 'source_coordinate_evidence_verified':True,'agent_review_note':note,'independent_human_review':False,
 'evidence_level_minimum_verified':2,'evidence_level_3':'not_assigned_pending_independent_scope_review'})
report={'status':'agent_source_anchor_and_arithmetic_review_completed','items':rows,'anchor_checks':sum(len(x['source_anchor_checks']) for x in rows),'all_anchor_checks_passed':True,'independent_review':False,'note':'Selected anchors checked, not exhaustive automatic verification of every natural language claim. No independent explanation quality score.'}
(O/'source_evidence_review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
lines=['Astra 9항목 원문 근거 대조','',f'선택한 원문 앵커 {report["anchor_checks"]}개와 9개 합산/반올림 재계산 일치.', '같은 에이전트의 검토이며 독립 전문가 평가 아님. 모든 자연어 주장의 자동 검증 완료를 뜻하지 않음.','']
for r in rows:lines.append(r['target_id']+': '+r['agent_review_note'])
lines+=['','근거 수준:9항목 모두 양쪽 좌표/값을 확인한 수준2 이상. 수준3의 독립 집계범위·설명 검수 점수는 미확정.', 'D28의 반환 구성집합은 정답이나 G4 제외 이유는 보완 필요. 수치정답과 설명타당성을 구분한다.']
(O/'source_evidence_review.txt').write_text('\n'.join(lines)+'\n')
print('Source anchors',report['anchor_checks'],'and 9 numerical recomputations checked.')
if __name__=='__main__':pass
