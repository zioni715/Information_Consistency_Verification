"""Build one current report, keeping superseded plans out of the narrative."""
import hashlib,json
from pathlib import Path
from datetime import datetime,timezone
B=Path(__file__).resolve().parents[1];H=B/'handoff';target=H/'GPT_experiment_full_handoff.txt'
if target.exists():
 archive=H/'history'/'GPT_experiment_full_handoff_before_final_cleanup.txt'
 if not archive.exists():archive.write_bytes(target.read_bytes())
def read(p):return json.loads((B/p).read_text())
raw=read('commercial_comparison/results/original_files/astra_max_v1/metrics.json')
score=read('commercial_comparison/results/original_files/astra_max_v1/evaluation.json')['metrics']
audit=read('review/evidence_audit.json');assert all(c['passed'] for c in audit['checks'])
assert score['relation_cells_correct']==9 and score['aggregation_type_and_cells_correct']==2
text='''GPT 전달용 최종 보고서: 탐색적 1차 실험과 동일 원본 문서 Astra 비교
작성 기준: 2026-12-08. 최신 확정 결과만 수록. 폐기된 계획은 history/에 별도 보존.

0. 핵심 결론과 보고 범위
초기 5단계 응용 방식은 일부 수량 관계 경로를 유지했으나 최종 수치 판정에 도달하지 못했다.
동일 원본 XLS2파일을 직접 제공한 GPT-6 Astra Max API는 이9개 정상 사례에서 대응·집계·수치
판정을 반환했고, 동결 정답에 대한 자동 대조를 통과했다.
이는 현재 응용 방식의 탐색적 결과 비교이며, 통제된 모델 성능 비교나 독립 시험 성능이 아니다.
기존5모듈의 독립 개발 필요성, 최적 모듈 수, 상용AI 대비 새 방법의 필요성은 아직 입증되지 않았다.
이번 적용 진단과 원본 Astra 비교는 현재 범위에서 종료한다. 추가 실험을 종료 조건으로 요구하지 않는다.
후속 방법/특정 baseline 개조의 선택은 문헌고찰과 실제 개선 필요성 검토 이후 결정한다.

1. 목적·RQ
목적: 초기5단계 방법을 실제 이종 건설 문서에 적용하고 수행 결과와 오류·보류 경로를 분석해
적용 가능성과 기술적 한계를 확인한다.
RQ1: 초기 방법의 End-to-End 및 단계별 수행 결과는 어떠한가?
RQ2: 오류·보류는 어디에서 관측되며 최종 판정 미도달과 어떻게 연결되는가?
상용 비교 질문: 같은 원본 문서를 제공한 범용 Astra가 지정한 수량 대응·집계·정합성 과업을 수행하는가?
모든 단계 의미 정확도, 불일치 탐지, 모듈별 인과적 기여도까지 답한 것으로 확대하지 않는다.

2. 데이터·정답·판정 규칙
동일 공사 전주만성지구A-2BL의 토목 내역서.XLS와 수량산출서_03.토공.xls,2원본파일.
초기 입력3시트: 공종별내역서, 전체토공집계표, 부지정지(횡단).
실제 기성청구의 전회/금회/누계 문서가 아니라 내역서와 수량산출서의 수량 비교다.
단일 프로젝트의 이미 검토된 개발 사례이며 독립 테스트셋이 아니다.
주 평가 단위: 내역서 토공 수량 대응9건. 정답은 사용자 검토 수량 대응이지 장비·규격 완전동등성이 아니다.
원시 저장값을 보존하고, 집계는 원시값을 합산한 뒤 정수 ROUND_HALF_UP을 한 번 적용한다.
이 규칙은 실험 비교 규칙이며 공사의 공식 수량처리 기준으로 주장하지 않는다.
공식 기준·운반거리·장비·규격 동등성은 미검토. 이 규칙상9건 모두 정상, 불일치 정답 없음.

정답 대상 | 내역서 셀 | 산출서 대응 | 관계 | 산출서 비교 원시값 → 정수
흙쌓기 노상 | D23 | C4 | 직접 | 4040.8 → 4041
흙쌓기 노체 | D24 | D4 | 직접 | 33560.356 → 33560
땅깎기 토사 | D26 | E4 | 직접 | 182.2 → 182
구조물터파기 | D28 | G13 또는 G5:G9 전체 | 집계 | 16210.37 → 16210
건축물터파기 | D29 | H10 | 직접 | 83714 → 83714
구조물 되메우기 | D31 | I13 또는 I5:I9 전체 | 집계 | 13105.55 → 13106
건축물 되메우기 | D32 | J10 | 직접 | 11604 → 11604
사토 | D34 | F16 | 저장된 반출 결과와 직접 비교 | 86818.81999999999 → 86819
순성토 | D35 | F18 | 저장된 반입 결과와 직접 비교 | 56234.464 → 56234
9관계의 필요한 구성 셀 관계는17개. 대표 셀과 구성집합 대안은 중복 합산하지 않는다.
G4는 부지정지토공으로 D28의 집계 범위 밖이다. 제외 근거는0수량이 아닌 공종·집계 범위 차이.
흙쌓기↔성토 용어 규칙은 모델 입력에 추가하지 않았다. 일반 동의어 사전을 정답으로 쓰지 않는다.

3. 초기5단계 본 실험: 입력·처리·출력·측정 결과
환경: 전용s2j/Sudowoodo/SMUTF/PALADIN Conda 환경 분리. 원시 출력·모델/가중치·설정 해시 보존.
이 실행은 기존 코드의 건설 항목 적용을 평가하며 각 원 논문의 벤치마크 재현이 아니다.

3.1 Information Extraction — Schema-to-JSON
입력: 원문 문맥 및 명시적207대상셀(내역서9/집계37/횡단161).
처리: 기존 추출 코어·프롬프트, gpt-4.1-mini-2025-04-14, 최대8pass/출력7000토큰.
출력: 셀값·유형·명칭·규격·단위·공종·역할·근거 좌표.
실행: 횡단 첫 응답 잘림 후 이어서 완료. 완료응답4회/48,846토큰.
결과:207/207반환, 누락/중복/추가셀0. 이는 반환 완전성이며 의미 정확도100%가 아니다.
진단: 필수 근거 누락548필드인스턴스, 좌표/입력 문맥 밖 근거11건.
횡단161셀 모두Other지만 모든셀이수량인것은아니므로161오분류로단정하지않음.
전처리 후28셀/22항목 유지,6개 그룹에서 터파기·되메우기 역할 혼합.
대표 정답셀5/9유지. 집계2건은 구성셀이남아 전체관계경로유지, 반입/반출2건은 누락.

3.2 Semantic Candidate Retrieval — Sudowoodo
입력:내역서9/산출서13,22항목. 산출서별 내역서 후보 검색.
처리:영어/다국어DistilBERT의pretrained/SSL,22텍스트·5epoch·실제5optimizer step.
출력:117가능쌍의유사도/순위. 검색방향과정답관계방향을구분.
평가:전체9관계와전처리생존7관계,전체17구성관계와생존15관계를함께보고.
모델/조건 | Top1 전체/조건부 | Top5 전체/조건부 | Top20 전체/조건부
영어 pretrained | 1/9,1/7 | 4/9,4/7 | 7/9,7/7
영어 SSL | 1/9,1/7 | 3/9,3/7 | 7/9,7/7
다국어 pretrained | 2/9,2/7 | 6/9,6/7 | 7/9,7/7
다국어 SSL | 1/9,1/7 | 6/9,6/7 | 7/9,7/7
Top20은내역서후보9개전부를포함하므로후보감축0%.7/9은전처리생존영향이며검색모델의구분성능아님.
Top20구성관계15/17,조건부15/15. 학습의일관된개선은관측되지않음.
경로복사로변한프로젝트메타데이터만정정했고ID·점수·순위불변확인.

3.3 Cross-document Item Alignment — SMUTF
입력:동일22항목/117쌍. 두검색모델의Top20쌍이같아독립234표본으로세지않음.
처리:열매칭특징/분류기를항목에적용한기존응용코드. 태그API2응답/3,318토큰.
조건:base30특징,태그32특징,같은32특징분류기의태그2특징0진단.
출력:수용쌍base115,태그106,태그0 115(각117중).
세조건모두알려진구성관계15/17,전체수량관계7/9수용.
태그조건추가수용91쌍은당시미검토. 미검토를FP로간주하거나Precision/F1산출하지않음.
태그로제외된9쌍도미검토라성능개선주장불가. 점수는확률/정답확정근거아님.
집계구성쌍수용은집계식생성·완전의미동등성검증과다르다.

3.4 Numerical Consistency Verification — PALADIN 응용
입력:22항목/106고유수용쌍,28셀수식경로.
처리:기존제약트리BFS/DFS. 원래범위휴리스틱0쌍진단은보존하고확정원문범위adapter사용.
출력:최초보류사유/조건플래그. 확정수치판정없음.
쌍단위최초보류:작업의미조건미통과104/106,역할·단위·다중성조건미통과2/106.
주9항목:정답경로7건은판정전보류,2건은상위누락. 판정도달0/9,반환판정정확도N/A.
수식28셀은스냅샷명시수식없어보류. 저장값reader이므로원본수식부재를뜻하지않음.
period_known/has_comparison/metadata_compatible은각0/106.
alignment_confirmed=False등고정값,정수반올림규칙미연결도존재.
따라서현재데이터와응용검증조건불일치의영향이있으며수치알고리즘/모듈구조자체실패로단정불가.
최초보류빈도는순차검사에서먼저만난조건이며원인의중요도나개선효과가아니다.

3.5 Error Explanation — 이번 실행에서 신규 추가한 출력 단계
입력:상위후보·보류사유·셀근거,평가정답미제공.
처리:gpt-4.1-mini,판정변경/새관계/새계산/가상오류주장을제한.
출력:9항목의후보보류설명.1응답/4,285토큰,구조검사9/9및에이전트검토.
독립설명품질미평가. 이9설명은후보전체요약이며참대응경로의7보류+2미도달과구분.
초기부터완성된기존모듈로소급표시하지않는다.

4. 주 상용AI 비교 — 동일 원본 XLS 직접 입력 Astra Max API
입력:동일2원본파일bytes의base64(input_file),내역서평가대상9셀,공통과업지시문과반올림규칙.
원본hash일치확인. 변환/외부추출JSON/정답대응셀/이전모델출력/용어사전은제공하지않음.
model=gpt-6-astra,reasoning.effort=max,외부도구없음,출력상한65536,store=false.
API는스프레드시트파싱·요약처리(문서상시트별최대첫1000행)를사용할수있다.
따라서아무지시없이파일만제공한실험도,모델문맥이원본전체와동일하다는실험도아니다.
결과:대응셀/완전구성집합9/9,집계유형·구성2/2,판정반환9/9,판정일치9/9.
관계·유형·원시값·계산값·반올림·판정공동자동검사9/9.
'''
text+=f"실측:완료요청{raw['wall_seconds']:.3f}초,첫출력{raw['first_output_seconds']:.3f}초.\n"
u=raw['usage'];text+=f"토큰:입력{u['input_tokens']:,},출력{u['output_tokens']:,},총{u['total_tokens']:,}. 출력중reasoning {u['output_tokens_details']['reasoning_tokens']:,}는재가산하지않음.\n"
text+='''근거검토:9항목수치/좌표자동대조. 추가인용일위대가_산근!A396의토사발생→사토장,
A479의토취장→현장표기를원본XLS에서읽기전용으로확인.
D28의G4=0언급만으로제외범위를정당화하지않고기존사용자공종범위정답을유지한다.
독립전문가의전체설명검수는없고모든자연어주장을완전검증한것도아니다.

5. 최종 비교 및 통제 한계
지표 | 초기5단계 | Astra 원본XLS 주비교
수량관계 | 경로7/9유지 | 출력대응9/9일치
집계2건 | 구성쌍경로2/2유지,연산생성평가아님 | 유형·완전구성2/2일치
최종판정도달 | 0/9 | 9/9
판정반환분정확도 | N/A | 9/9정상
공동완료 | 판정없어0/9 | 공동자동검사9/9
토큰 | GPT기록부분합56,449 | 187,815
전체시간 | 동일경계계측N/A | 246.338초
불일치탐지Recall/F1 | N/A | N/A

같은원본문서를대상으로하지만실제접근정보·처리경로는같지않다.
초기는필터·그룹화손실과제약/비교규칙미연결이있고,Astra는원본문맥과규칙을직접제공받았다.
따라서‘현재5단계처리방식보다Astra직접처리가더완전한결과를반환’했다고해석한다.
‘Astra모델이본질적으로우수’,‘5단계구조가틀림’,‘더빠름/저렴함’으로해석하지않는다.
토큰비교는로컬계산·준비시간·실패요청및전체비용을포함한효율성비교가아니다.

6. 보조 실험과 baseline 탐색 진단 (주 비교와 분리)
6.1 원문3시트JSON Astra:9/9대응·판정,집계2/2.250.062초/33,571토큰.
이는주원본첨부결과를대신하지않는보조조건. 입력범위/파싱/캐시차이로한번의시간차를우열로보지않음.
6.2 MatchGPT계열진단:같은22항목117쌍원문형모두No,수량과업형모두Unknown.
6.3 셀분리28항목171쌍/원문근거/4라벨:직접5,집계구성0,비대응152,보류14.
알려진구성관계4/17수용이나유형일치0/17,전체관계0/9.
추가직접1쌍D28↔G4는사용자검토비대응. 근거는공종계층·집계범위차이,0수량아님.
입력표현·과업·출력형식이함께달라단일요인ablation아님. MatchGPT일반부적합의증거아님.
위진단은현재조건의baseline채택을뒷받침하지못했지만,특정새baseline개조필요성도입증하지않음.

7. 평가의 신뢰성·미평가 범위
정답셋/원본hash/반올림/원시출력/검색순위/매칭수용/검증상태/추적표를별도계산경로로대조:
80/80검사일치. 같은에이전트검토이며독립사람검증아님.
JSON Astra선택앵커28곳/9산술확인,원본Astra추가운반방향2셀확인.
정보추출전체의미정확도,전체매칭F1,불일치탐지,독립설명품질,인과적모듈기여도,독립일반화는미평가.
정상9건처리가가능했다는것과실제오류탐지가검증됐다는것은다르다.
자동검사의허용오차1e-6은원시부동소수계산대조에만사용. 최종수량규칙은정수HALF_UP유지.
현재범위는탐색적적용/기술적한계분석으로종료가능하며위한계를메우는추가실험은종료필수조건아님.

8. RQ 답변·최종 결론·후속 판단 기준
RQ1:초기파이프라인은207셀을반환하고7/9관계경로를유지했으나최종판정0/9.
Astra직접입력은9/9대응·판정과집계2/2를반환하고자동대조통과. 통제된모델정확도우열주장아님.
RQ2:추출/전처리에서2개정답경로소실,나머지7건은검증조건미충족으로보류.
수량역할/원문근거보존,집계관계표현,데이터와검증규칙연계가후속검토요구사항이다.
최대병목의인과순위/개선효과는확정하지않음.

발표 결론 문장
“초기5단계방법론의실제문서적용결과일부대응경로는유지됐으나최종수치판정에는도달하지
못했습니다. 반면동일원본문서를입력한Astra Max API는평가대상9개정상수량관계에서대응식별,
집계구성및수치판정을수행했고자동검사를통과했습니다. 이차이는현재응용방식의차이이며
통제된모델비교가아닙니다. 향후에는상용AI활용가능성을고려해불일치탐지·문서일반화·
근거신뢰성·운영효율성에서개선이필요한지검토한뒤적절한기존방법과개선방향을선택하겠습니다.”

이후 문헌고찰의 질문 (아직 Astra의 한계로 입증된 결과가 아님)
- 실제불일치가있어도정확히식별하는가?
- 다른프로젝트/양식/공종에서도수행하는가?
- 원문셀·집계범위를일관되게추적하고보류를적절히표시하는가?
- 반복/규모확대시시간·토큰·비용·재현성이어떠한가?
새방법/모듈구조변경/baseline개조를미리확정하지않고교수님과판단기준을논의한다.

9. 랩미팅 권장 구성
1 목적·RQ·탐색적범위
2 데이터·수량정답·반올림규칙·정상편향
3 5단계구조와실행/연결조건
4 단계별측정결과와N/A항목
5 9관계의오류·보류경로
6 동일원본Astra주비교와근거사례
7 입력/규칙차이·해석한계·보조진단
8 RQ답변및후속판단질문

10. GPT에 요청할 작업
이최종본을기준으로슬라이드별제목·핵심주장·결과표·발표대본을작성하라.
본실험/원본Astra주비교/보조진단을구분하고각지표의분모·관찰단위를표시하라.
후보경로유지와최종대응정답,보류와오판,구성쌍수용과집계연산을혼동하지마라.
미검토를오답으로,N/A를0으로,자동검사를독립전문가검수로바꾸지마라.
추가일반서비스UI실험·다른상용모델비교는현재요구사항이아니다.
현재관찰로Astra한계·연구공백·새baseline개조필요성을단정하거나새수치를만들지마라.

11. 근거 자료 (모든 경로는261206기준)
'''
sources=['ground_truth/quantity_reference_v1.json','reports/extraction_summary.txt','reports/retrieval_evaluation.json','reports/alignment_evaluation.json','reports/verification_evaluation.json','reports/explanation_summary.txt','reports/rq2_item_trace.tsv','review/evidence_audit.json','commercial_comparison/results/original_files/astra_max_v1/metrics.json','commercial_comparison/results/original_files/astra_max_v1/output.json','commercial_comparison/results/original_files/astra_max_v1/evaluation.json','commercial_comparison/results/original_files/astra_max_v1/extra_source_evidence_check.json','commercial_comparison/results/B_api/astra_max_v1/metrics.json','baseline_review/relation_v2/evaluation.json']
sources += ['reports/stage_time_and_tokens.txt','reports/stage_time_and_tokens.json']
text = text.replace('6. 보조 실험과 baseline 탐색 진단 (주 비교와 분리)', '5.1 모듈별 시간·토큰 측정 범위\n' + (B/'reports/stage_time_and_tokens.txt').read_text() + '\n6. 보조 실험과 baseline 탐색 진단 (주 비교와 분리)')
text+='\n'.join(sources)+'\n'
# Attach item trace only: no stale future plans or superseded condition text.
text+='\n付録:9項目追跡表\n'.replace('付録:9項目追跡表','부록:9항목 추적표')+(B/'reports/rq2_item_trace.tsv').read_text()
target.write_text(text)
manifest={'report':target.name,'report_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'status':'final_current_scope_only','previous_version':'history/GPT_experiment_full_handoff_before_final_cleanup.txt','sources':[{'path':p,'sha256':hashlib.sha256((B/p).read_bytes()).hexdigest()} for p in sources]}
(H/'source_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print('Rebuilt current-only handoff:',len(text),'characters;',len(sources),'sources; previous version preserved.')
if __name__=='__main__':pass
