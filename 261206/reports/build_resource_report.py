"""Aggregate saved time/usage only. Never infer durations from mtimes or rerun models."""
from pathlib import Path
from collections import Counter
import json
B=Path(__file__).resolve().parents[1]
def read(p):return json.loads((B/p).read_text())
rows=[];exjobs=[];tok=Counter()
for job in ['d01_s002','d02_s001','d02_s002']:
 m=read(f'modules/schema_to_json/runs/{job}/execution_metadata.json');u=Counter()
 for r in m['responses']:
  for k in ['prompt_tokens','completion_tokens','total_tokens']:u[k]+=r['usage'].get(k,0)
 exjobs.append({'job':job,'wall_seconds':m['wall_seconds'],'calls':len(m['responses']),'usage':dict(u),'started':m['started_at_utc'],'finished':m['finished_at_utc']});tok.update(u)
rows.append({'stage':1,'name':'Information Extraction','overall_wall_seconds':None,'measured_job_seconds_sum':sum(x['wall_seconds'] for x in exjobs),'jobs':exjobs,'api_responses':4,'input_tokens':tok['prompt_tokens'],'output_tokens':tok['completion_tokens'],'total_tokens':tok['total_tokens'],'boundary':'Per-job wall includes job retries; partial parallelism and separate pilot. Sum is work-duration sum, NOT stage elapsed.'})
training=[]
for model in ['distilbert','distilbert_multilingual']:
 t=read(f'modules/sudowoodo/results/{model}/training.json');training.append({'model':model,'epochs':len(t['epochs']),'training_epoch_seconds_sum':sum(x['seconds'] for x in t['epochs'])})
rows.append({'stage':2,'name':'Semantic Candidate Retrieval','overall_wall_seconds':None,'training_only':training,'api_responses':0,'input_tokens':None,'output_tokens':None,'total_tokens':None,'token_status':'not_applicable_local_models','boundary':'Epoch training only; excludes model loading, embedding, candidate ranking and file IO outside epoch timer.'})
tags=read('modules/smutf/tags/summary.json');sm=read('modules/smutf/results/summary.json')
rows.append({'stage':3,'name':'Cross-document Item Alignment','overall_wall_seconds':None,'local_computation_seconds':sm['elapsed_seconds'],'tag_api_wall_seconds':None,'api_responses':tags['calls_including_rejected'],'input_tokens':tags['usage']['prompt_tokens'],'output_tokens':tags['usage']['completion_tokens'],'total_tokens':tags['usage']['total_tokens'],'boundary':'Local main-block timer includes embedding/features/classifiers for both candidate paths and variants. Module imports/model loading and separately generated tag API are excluded.'})
pal=read('reports/verification_execution_audit.json')
rows.append({'stage':4,'name':'Numerical Consistency Verification','overall_wall_seconds':None,'engine_seconds':pal['engine_elapsed_seconds'],'api_responses':0,'input_tokens':None,'output_tokens':None,'total_tokens':None,'token_status':'not_applicable_no_api','boundary':'Recorded engine interval only, not source adapter, process startup or full stage.'})
exp=read('modules/error_explanation/execution_metadata.json')
rows.append({'stage':5,'name':'Error Explanation','overall_wall_seconds':None,'api_request_seconds':exp['wall_seconds'],'api_responses':1,'input_tokens':exp['usage']['prompt_tokens'],'output_tokens':exp['usage']['completion_tokens'],'total_tokens':exp['usage']['total_tokens'],'boundary':'One successful request wall time, before/after output parsing not full stage.'})
usage={k:sum(r[k] or 0 for r in rows) for k in ['input_tokens','output_tokens','total_tokens']}
assert usage['total_tokens']==56449 and usage['input_tokens']+usage['output_tokens']==usage['total_tokens']
commercial=[]
for cond,path in [('original_XLS_primary','commercial_comparison/results/original_files/astra_max_v1/metrics.json'),('structured_JSON_auxiliary','commercial_comparison/results/B_api/astra_max_v1/metrics.json')]:
 m=read(path);u=m['usage'];commercial.append({'condition':cond,'wall_seconds':m['wall_seconds'],'first_output_seconds':m['first_output_seconds'],'input_tokens':u['input_tokens'],'output_tokens':u['output_tokens'],'reasoning_tokens_included_in_output':u['output_tokens_details'].get('reasoning_tokens'),'total_tokens':u['total_tokens'],'boundary':'Single successful HTTP request to terminal streamed response/output saving; no preparation time; model max reasoning.'})
report={'status':'saved_measurements_aggregated_no_new_execution','stages':rows,'main_pipeline_reported_usage':usage,'main_pipeline_api_responses':7,'whole_pipeline_wall_seconds':None,'whole_pipeline_time_status':'not_measured_do_not_sum_mixed_or_parallel_intervals','commercial_api_runs':commercial,'unknown_usage_failures':'Do not treat network/format failures without usage as zero billed tokens. Successful persisted responses include extraction length-truncated pass.','excluded_from_main_pipeline_usage':'MatchGPT/4-label development pilots, Astra comparisons, document preparation and environment setup.'}
(B/'reports/stage_time_and_tokens.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
lines=['モジュール別実行時間・APIトークン集計'.replace('モジュール別実行時間・APIトークン集計','모듈별 실행 시간·API 토큰 사용량'),'',
'이번 표는 기존 로그만 집계했다. 재실행·추정은 하지 않았다.',
'단계 전체시간이 없는 경우 측정된 구간만 표시한다. 아래 시간들을 더해 전체 처리시간으로 보고하지 않는다.','',
'단계 | 기록된 시간 | 시간 범위/미계측 | 입력토큰 | 출력토큰 | 총토큰 | 완료 API응답',
f'1 추출 | 작업별11.535초/39.294초/139.006초 | 작업합{rows[0]["measured_job_seconds_sum"]:.3f}초; 일부병렬이므로단계소요시간아님 | {usage["input_tokens"]-rows[2]["input_tokens"]-rows[4]["input_tokens"]:,} | {rows[0]["output_tokens"]:,} | {rows[0]["total_tokens"]:,} | 4',
f'2 검색 | 영어학습{training[0]["training_epoch_seconds_sum"]:.3f}초/다국어학습{training[1]["training_epoch_seconds_sum"]:.3f}초 | epoch합만; 로딩·임베딩·검색전체미계측 | N/A | N/A | N/A | 0',
f'3 대응 | 로컬계산{sm["elapsed_seconds"]:.3f}초 | 두후보경로·변형조건전체계산; 로딩제외·태그API시간미계측 | {rows[2]["input_tokens"]:,} | {rows[2]["output_tokens"]:,} | {rows[2]["total_tokens"]:,} | 2',
f'4 수치검증 | 엔진{pal["engine_elapsed_seconds"]:.3f}초 | 전처리·시작/로딩포함단계전체아님 | N/A | N/A | N/A | 0',
f'5 설명 | API{exp["wall_seconds"]:.3f}초 | 성공요청구간; 입력준비/파싱전체아님 | {rows[4]["input_tokens"]:,} | {rows[4]["output_tokens"]:,} | {rows[4]["total_tokens"]:,} | 1',
f'초기5단계 기록합 | 전체시간N/A | 시간구간중복/경계상이로합산불가 | {usage["input_tokens"]:,} | {usage["output_tokens"]:,} | {usage["total_tokens"]:,} | 7','',
'정보 추출 상세 (API 사용량 합계는4회응답, 횡단첫잘린응답도포함)']
for j in exjobs:lines.append(f'{j["job"]}: {j["wall_seconds"]:.6f}초, 응답{j["calls"]}회, 입력{j["usage"]["prompt_tokens"]:,}/출력{j["usage"]["completion_tokens"]:,}/총{j["usage"]["total_tokens"]:,}.')
lines+=['','상용AI 비교 (초기5단계사용량에더하지않음)','조건 | 성공요청시간 | 첫텍스트까지 | 입력 | 출력 | 총토큰']
for x in commercial:lines.append(f'{x["condition"]} | {x["wall_seconds"]:.3f}초 | {x["first_output_seconds"]:.3f}초 | {x["input_tokens"]:,} | {x["output_tokens"]:,} | {x["total_tokens"]:,}')
lines+=['','표기 원칙',
'- 로컬모듈의API토큰은N/A이며LLM이없다는뜻이다. 숨겨진/미보고토큰을0으로간주하지않는다.',
'- 토큰은공급자usage의입력/출력/합계다. 캐시·reasoning은부분집합이므로재가산하지않는다.',
'- SMUTF태그의사용불가/기각응답도저장된usage에포함.7응답은논리과업개수가아니다.',
'- 추출중집계/횡단작업은거의동시에시작. 작업별시간합189.834초를실제병렬소요시간으로표시하지않는다.',
'- 예비내역서작업과후속2작업사이대기/사용자개입시간을한번의자동파이프라인시간으로묶지않는다.',
'- epoch시간과추론시간을혼동하지않는다. SMUTF2.202초는117쌍한조건/한경로의개별시간이아니다.',
'- 전체시간을Astra246.338초와비교한속도향상배수는미산출. 누락된타이머를파일수정시각으로복원하지않는다.',
'- MatchGPT/4라벨진단과Astra는후속별도실험. 초기방법의56,449토큰에합산하지않는다.',
'- 현재범위종료를위해전체시간을재측정하는유료실험을추가하지않는다. 향후통제비교시같은경계타이머를구현한다.','',
'근거 파일',
'modules/schema_to_json/runs/*/execution_metadata.json',
'modules/sudowoodo/results/{distilbert,distilbert_multilingual}/training.json',
'modules/smutf/results/summary.json; modules/smutf/tags/summary.json',
'reports/verification_execution_audit.json',
'modules/error_explanation/execution_metadata.json',
'commercial_comparison/results/{original_files,B_api}/astra_max_v1/metrics.json']
(B/'reports/stage_time_and_tokens.txt').write_text('\n'.join(lines)+'\n')
print(json.dumps({'main_usage':usage,'extraction_job_sum_seconds':rows[0]['measured_job_seconds_sum'],'training_only_seconds':training,'overall_wall':'not_measured'},ensure_ascii=False))
