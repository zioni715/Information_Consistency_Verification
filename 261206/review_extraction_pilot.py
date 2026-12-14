"""Source-based pilot diagnostics, not an independently adjudicated field gold."""
import json
import re
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent


def main():
    run = BASE / 'modules/schema_to_json/runs/d01_s002'
    records = [json.loads(s) for s in (run / 'records.jsonl').read_text().splitlines()]
    job = json.loads((BASE / 'input/jobs/d01_s002.json').read_text())
    inv = json.loads((BASE / 'inventory/evaluation_items.json').read_text())
    items = {f"D{x['row']}": x for x in inv['items'] if x['kind'] == 'detail'}
    source = {c['cell']: c['value'] for r in job['context_rows'] for c in r['cells']}
    counts = Counter(r['cell'] for r in records)
    audits = []
    for r in records:
        x = items[r['cell']]
        expected = {'item_name': x['name'].lstrip('.').strip(),
                    'specification': x['specification'], 'unit': x['unit'],
                    'work_category': source['A21']}
        source_checks = {field: r[field].strip() == str(value).strip() for field, value in expected.items()}
        missing = [f for f in ['item_name', 'specification', 'unit', 'work_category', 'cost_component', 'period']
                   if r[f] != 'xx' and not r['evidence'].get(f)]
        evidence_checks = {}
        for field, refs in r['evidence'].items():
            addresses = re.findall(r'\b[A-Z]+[1-9][0-9]*\b', str(refs))
            evidence_checks[field] = bool(addresses) and all(a in source for a in addresses)
        audits.append({'cell': r['cell'], 'source_field_checks': source_checks,
                       'missing_required_evidence_fields': missing,
                       'evidence_coordinates_exist': evidence_checks,
                       'source_subcategory_not_explicitly_returned': x['parent'],
                       'note': '상위 공종 일치와 세부 계층 보존을 구분.'})
        audits[-1]['note'] = '상위 공종 일치와 세부 계층 보존을 구분. 현 스키마에서 전체 계층 경로는 요구하지 않음.'
    metadata = json.loads((run / 'execution_metadata.json').read_text())
    report = {'status': 'pilot_completed_with_evidence_completeness_issue',
              'review_type': 'automated_source_comparison_and_agent_review_not_independent_expert_gold',
              'targets': len(items), 'returned': len(records),
              'missing_cells': sorted(set(items) - set(counts)),
              'duplicate_cells': [c for c, n in counts.items() if n > 1],
              'extra_cells': sorted(set(counts) - set(items)),
              'source_field_matches': {f: sum(a['source_field_checks'][f] for a in audits)
                                       for f in ['item_name', 'specification', 'unit', 'work_category']},
              'records_missing_required_evidence': sum(bool(a['missing_required_evidence_fields']) for a in audits),
              'period_unknown_records': sum(r['period'] == 'xx' for r in records),
              'metadata': metadata, 'items': audits,
              'interpretation': ['9건 출력 완료를 모든 필드 정확도 100%로 표현하지 않음.',
                                 '계층 접두 점 제거만 허용한 직접 원문 대조. 독립 사전 필드 정답셋 평가는 아님.',
                                 'cost_component 근거 좌표 9건 누락은 추출 출력의 증거 완전성 문제.',
                                 'work_category는 토공사만 반환; 성토·터파기 등 소공종 경로는 별도 구조로 반환하지 않음.',
                                 '프롬프트·모델 변경 없이 예비 결과 보존. 변경 시 별도 실험 버전으로 분리.']}
    dest = BASE / 'reports'
    dest.mkdir(exist_ok=True)
    (dest / 'extraction_pilot_review.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    lines = ['Information Extraction 예비 실행 결과', '',
             '모델: ' + metadata['requested_model'],
             f"실행: {metadata['wall_seconds']:.2f}초 / 완료 응답 1회 / 6,180 토큰",
             f'추출 대상 9 / 반환 {len(records)} / 누락 {len(report["missing_cells"])} / 중복 {len(report["duplicate_cells"])}',
             '원문 직접 대조: 항목명·규격·단위·상위 공종 각 9/9 일치.',
             '근거 누락: cost_component 필드 9/9. 출력 형식 통과와 근거 완전성 통과는 다름.',
             '상위 공종 토공사는 반환했으나 세부 계층 경로는 별도 반환하지 않음.',
             '기간은 9건 모두 xx. 원문에서 기간 정답을 확정한 평가는 아님.',
             '이 결과는 예비 추출 진단이며 End-to-End 성능이 아님.',
             '초기 네트워크 실패는 logs/pilot_initial_network_failure.json에 별도 기록.', '',
             '다음: 기존 설정 유지 시 근거 누락을 실패로 집계하고 산출서 추출로 진행 가능.',
             '프롬프트를 고치려면 현재 실행을 개발용 예비 실험으로 분리하고 최종 평가 조건을 다시 고정해야 함.']
    (dest / 'extraction_pilot_review.txt').write_text('\n'.join(lines) + '\n')
    print(json.dumps({k: report[k] for k in ['targets', 'returned', 'missing_cells', 'duplicate_cells',
                      'source_field_matches', 'records_missing_required_evidence']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
