# 해커톤 당시 테스트 학습 자료

기준 커밋 475955d의 테스트 관련 절을 원문으로 보존했습니다. 당시 점수 정책과 실행 절차는 현재 버전과 다릅니다. [현행 문서](../architecture.md)에서 변경된 내용을 확인할 수 있습니다.

원문 파일 · PROJECT_SETUP.md

## 14. 테스트

Frontend:

```bash
npm run build
```

Backend Syntax:

```bash
python -m compileall app
```

Backend Test:

```bash
pytest
```

Health:

```text
GET http://localhost:8000/api/v1/health
```

필수 테스트:

- 질문 Validation
- Progress Polling 종료
- API Schema
- Trust Score 계산
- Deterministic Check
- 추가 설명과 모순 구분
- Provider Timeout
- DB 저장

---

원문 파일 · PROMPTS.md

## 23. 테스트

```text
[ ] 계산 질문 → calculation / deterministic
[ ] 안정적 사실 → simple_fact / authoritative_fact
[ ] 최신 정보 → current_information / web_evidence
[ ] 비교 질문 → comparison / mixed
[ ] 추가 설명 차이 → contradiction·logic_issue 없음
[ ] Supporting 미언급 → Core Consensus 높음
[ ] 공식 출처 직접 지지 → verified
[ ] 최신 수치 충돌 → agreement·consensus 하락
[ ] 실제 자기모순 → logic_issues 생성
[ ] 존재하지 않는 Citation 생성 안 함
```

---

원문 파일 · PROGRESS.md

## 6. 점수 관련 필수 테스트

```text
[ ] 추가 설명 차이 → Consensus·Logic 고득점
[ ] 미언급 → 모순 처리 안 함
[ ] 25 × 4 → Deterministic Check 성공
[ ] 원소기호 → 공식 출처 직접 검증
[ ] 최신 날짜 충돌 → Evidence·Freshness 하락
[ ] Supporting Claim 미검증 → 전체 과도한 감점 없음
[ ] 동일 Risk 중복 감점 없음
[ ] 점수 이유 UI 표시 가능
```

---

원문 파일 · TRUST_SCORE.md

## 18. 테스트

```text
[ ] 추가 설명 차이 → Consensus·Logic 95 이상
[ ] Supporting Claim 미언급 → Core Consensus 큰 감점 없음
[ ] 계산 검증 성공 → Evidence Support 100
[ ] 공식 사실 직접 검증 → Evidence Support 95 이상
[ ] 최신 수치 충돌 → Evidence·Consensus·Freshness 하락
[ ] Core 2개 verified + Supporting 1개 unsupported → 과도한 하락 없음
[ ] 실제 자기모순 → Logic 감점
[ ] 동일 Risk 중복 → 한 번만 감점
[ ] 동일 모순 → Penalty 중복 없음
```

---
