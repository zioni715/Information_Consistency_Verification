import csv,json
from pathlib import Path
p=Path(__file__).resolve().parent
rows=[
['Schema-to-JSON','표+스키마 → 셀별 구조화 레코드','4개 도메인 표; 추출 F1','추출 baseline 유지 후보','수량 역할·계층·근거 필드를 과업에 맞게 정의; 집계 대응은 별도','https://aclanthology.org/2024.findings-emnlp.600/','https://github.com/bflashcp3f/schema-to-json'],
['Sudowoodo','항목 표현 학습 → 후보 검색/쌍 대응 등','DI&P의 검색·매칭 등 과업별 지표','기존 검색 비교군','22개 텍스트 SSL 결과로 일반 성능 판단 금지; 집계 계산 별도','https://arxiv.org/abs/2207.04122','https://github.com/megagonlabs/sudowoodo'],
['SMUTF','열 정보·태그·혼합 특징 → 열 대응','HDXSM 등; macro-F1/macro-AUC','스키마 대응 참고; 주 항목 baseline 우선순위 낮음','열 분포 특징을 개별 공사 항목에 전이한 정당성 검토 필요','https://doi.org/10.1016/j.is.2025.102570','https://github.com/fireindark707/Python-Schema-Matching/tree/hxl_tag'],
['PALADIN','데이터+프로세스 제약 스키마 → 제약 충족 결과','20개 데이터셋/53 testbeds; 검증 시간 중심','제약 검증 참고 비교군','관계·수량 규칙을 자동 발견하는 전체 시스템 아님; 공식 prototype 연결 부담','https://doi.org/10.1016/j.inffus.2024.102557','https://github.com/SDM-TIB/PALADIN'],
['MatchGPT','두 엔터티 설명+프롬프트 → 대응 판단','엔터티 대응 벤치마크; 원 논문 세부 점수 재검토 필요','새 대응 baseline 우선 타당성 검토 후보','수량 대응 정의로 프롬프트 변경은 과업 적응; 집계/정밀도 검증은 확장','https://github.com/wbsg-uni-mannheim/MatchGPT','https://github.com/wbsg-uni-mannheim/MatchGPT'],
['Ditto','직렬화된 항목쌍 → 이진 대응 분류','ER_Magellan/WDC; 대응 평가','라벨 확보 후 학습 비교군','소량 9관계로 학습·검증·시험 분리 불충분; 한국어 적용 별도 확인','https://arxiv.org/abs/2004.00584','https://github.com/megagonlabs/ditto'],
['SHACL','RDF 그래프+shapes → 검증 보고서','표준 명세; 학습 모델의 SOTA 점수 없음','KG 제약 표현 선택지','RDF 구축과 집계 질의 설계 필요; 자동 매칭 방법이 아님','https://www.w3.org/TR/shacl/','https://www.w3.org/TR/shacl/'],
]
with (p/'method_comparison.tsv').open('w',newline='') as f:
 w=csv.writer(f,delimiter='\t');w.writerow(['method','original_task','evaluation_context','provisional_role','adaptation_or_limit','primary_reference','code_or_spec']);w.writerows(rows)
(p/'selection_brief.txt').write_text('''후속 baseline 선정 검토 — 2026-12-07
상태: 1차 문헌·공식 저장소 검토. 최종 선정·설치·실행 전. 최신 SOTA 전수 조사 아님.

1. 실험에서 baseline 요구사항으로 연결되는 근거
- 정답 관계 2/9가 전처리에서 사라짐 → 셀 좌표·수량 역할·계층을 보존해야 한다.
- 7/9 관계는 후보 구성쌍이 유지됐으나 모두 보류 → 관계 점수뿐 아니라 실행 가능한 비교 입력이 필요하다.
- 집계 2관계는 구성쌍 수용과 집계식 생성이 다름 → 대응집합·집계 연산을 명시해야 한다.
- 검증 연결 코드의 고정값·비교 규칙 부재 → 모델 교체와 연결 코드 수정을 분리 평가해야 한다.
이 관찰은 대응 모듈이 가장 큰 인과적 병목이라는 증거는 아니다.

2. 선정 기준 (점수로 임의 순위화하지 않음)
필수: 원문 파일/시트/셀 추적, 한국어 공종 문맥 입력 가능, 미대응·보류 표현,
수량 대응과 완전 의미 동등성 구분, 공식 코드 또는 재현 가능한 명세,
실행 비용·버전·입출력 기록, 단일 모듈 변경이 가능한 인터페이스.
확장 적합성: 집계 대응집합 및 직접/합계 관계 표현, 수치값을 근거와 함께 보존,
모델 판단과 Decimal 수치 연산 분리, 학습 라벨 요구량, 새 환경 의존성 부담.
코드 공개만으로 설치 용이성·한국어 성능·지속 유지보수를 보장하지 않는다.
각 후보의 라이선스/commit/실제 설치 검증은 아직 수행하지 않았다.

3. 보관한 4개 논문의 해석
Schema-to-JSON: 셀별 구조화 추출 연구. 추출 참고군으로 유지할 수 있다.
Sudowoodo: 여러 데이터 통합 과업의 표현 학습. 이번 5 step 결과는 논문의 일반 한계가 아니다.
SMUTF: 열 스키마 대응. 항목 간 수량 대응에 곧바로 적합하다고 볼 수 없다.
PALADIN: 프로세스 기반 제약 검증. 관계 발견·수량 집계 규칙 생성은 별도다.
논문 성능 수치를 서로 비교해 순위를 만들지 않는다. 과업·데이터·평가 단위가 다르다.
세부 데이터셋별 점수와 설정을 완전히 대조한 정식 systematic review는 아직 아니다.

4. 잠정 후보와 추천
우선 타당성 검토: MatchGPT 계열의 항목쌍 대응.
공식 저장소에 프롬프트·데이터·코드가 있고, 현재처럼 과업 라벨이 적은 상황에서
학습형 matcher보다 먼저 입력·출력 정의를 검토하기 적합하다는 실무적 판단이다.
이 판단은 한국어 건설 문서 성능이나 유지보수성을 검증한 결과가 아니다.
기존 API 재사용 시 모델 변경의 영향과 프롬프트 변경의 영향을 구분한다.

MatchGPT 원래 과업의 동일 엔터티 판단과 이번 수량 대응은 다르다.
따라서 원 프롬프트 조건과 수량 대응용 적응 조건을 별도 명명하고 변경점을 기록해야 한다.
직접 대응 baseline의 이름을 그대로 1:N 집계 발견 시스템 전체 이름으로 사용하지 않는다.

보조 비교군: 문자열/문맥 기반 단순 대응 + 결정적 수치 비교.
이는 기존 논문의 재현이 아닌 자체 구현한 투명한 하한 비교군이다.
학습 비교군: Ditto는 라벨과 분리된 개발/시험 데이터가 확보된 뒤 검토한다.
현 9개 관계를 학습과 시험에 중복 사용하여 성능 개선을 주장하지 않는다.

5. RAG·KG·Ontology 검토 방향
RAG: 검색으로 어떤 원문 근거를 추가할지 먼저 정의한다. 현재 소규모 후보에서는
검색 실패와 전체 문맥 길이 문제를 구분하고, 추가 검색이 필요한지 측정해야 한다.
KG: 항목-공종-수량역할-집계구성 관계를 명시하는 선택지다. 그래프 생성 비용을 기록한다.
Ontology: 공종 및 역할 관계의 의미 정의에 사용할 수 있으나 9개 정답을 사전으로
그대로 넣어 시험하면 누출이다. 사용자 검토 대응은 평가 전용으로 분리한다.
SHACL: 그래프 조건 검증을 위한 공식 명세이며 자동 문서 대응 baseline을 대신하지 않는다.
KG/RAG를 먼저 필수 아키텍처로 확정하지 않는다. 같은 입력·규칙에서 추가 효과를 비교한다.

6. 후속 비교 실험 초안 (이번 1차 실행과 별도)
A 대응 모듈만 비교: 동일한 입력 표현·후보·수치 규칙에서 단순 비교군과 LLM 대응을 비교.
B 표현 확장: A를 고정하고 계층·수량 역할·근거 문맥을 추가하는 조건 비교.
C 집계 확장: 직접 대응과 집계 대응을 분리 평가. 생성한 대응집합과 연산자를 함께 채점.
A→B→C는 설계 제안이며 아직 구현·실행하지 않았다. 모듈 수 5→3 확정도 아니다.
정답 입력을 주는 진단은 oracle 조건으로 표시하고 실제 추출 End-to-End 결과와 분리한다.
이 9개 관계는 이미 설계 중 반복 검토했으므로 개발 사례로 취급한다.
다른 문서/공종의 보지 않은 검토 정답을 별도 시험으로 확보해야 일반화 개선을 주장할 수 있다.
수량 유사도를 대응 근거에 사용한다면, 수치 변조 후에도 관계를 유지하는지 확인해야 한다.
불일치 사례를 추가하면 원본 정상과 별도 구성한 진단 자료를 반드시 구분한다.

7. 평가 계획
대응: 검토 완료 정답의 precision/recall/F1, 집계집합 완전 일치, 미대응/보류.
검색: 필요 구성 관계의 Recall@K와 후보 감축률을 함께 보고.
수치: 판정 도달률, 답변 정확도, 정상/불일치별 성능; 보류 분리.
운영: API 호출/토큰, 로딩 포함 실행 시간, 환경 의존성, 원문 근거 보존율.
정답 미완성 범위는 N/A. 모델 점수를 확률로 해석하지 않는다.

8. 다음 작업의 종료 조건
MatchGPT 논문의 프롬프트·평가 프로토콜 및 코드 실행 경로를 더 자세히 확인하고,
이번 수량 대응과 다른 점을 명시한 최소 실행 명세를 만든다.
그 전에는 ‘baseline 선정 완료’, ‘SOTA 선정’, ‘성능 개선 가능 확인’으로 발표하지 않는다.

출처 및 사실/판단 구분
method_comparison.tsv의 primary_reference/code_or_spec가 외부 1차 출처다.
논문 과업·저장소 존재는 출처 확인 사실. 적합성·우선순위는 이번 실험에 대한 판단이다.
외부 페이지 확인일 2026-12-07. 원본 결과 근거: ../reports/rq1_rq2_report.txt.
''')
(p/'review_status.json').write_text(json.dumps({'status':'preliminary_screening_completed_not_final_selection','checked_date':'2026-12-07','methods_screened':len(rows),'preferred_feasibility_candidate':'MatchGPT_for_item_correspondence_only','whole_pipeline_baseline_selected':False,'installed_new_dependencies':False,'executed_new_models':False,'next':'inspect_original_prompts_and_protocol_before_minimal_execution_spec','sources':[{'method':r[0],'paper_or_spec':r[5],'repository':r[6]} for r in rows]},ensure_ascii=False,indent=2)+'\n')
print('Saved comparison of 7 methods/specifications and provisional selection brief.')
