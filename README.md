# TrustLens

**다중 생성형 AI 답변의 근거 기반 신뢰성 검증 플랫폼**

[![Backend QA CI](https://github.com/leekyuchan0215/deut-trustlens/actions/workflows/backend-ci.yml/badge.svg?branch=main)](https://github.com/leekyuchan0215/deut-trustlens/actions/workflows/backend-ci.yml?query=branch%3Amain)

> 생성형 AI의 답변을 그대로 신뢰하는 대신, **어떤 주장이 어떤 근거에 의해 지지되거나 반박되는지** 확인할 수 있는 검증 시스템입니다.

| 프로젝트 구성 | 품질 검증 성과 |
| :--- | :--- |
| 4인 해커톤 팀 프로젝트 및 후속 리팩토링 | 자동화 테스트 **170/170 PASS** |
| GPT · Claude · Gemini 답변 비교 및 근거 검증 | 제품 결함 **5건 발견 및 수정** |
| 독립 계산, 문서 검색, 근거 기반 점수화 | 핵심 3개 모듈 커버리지 **68% → 99.24%** |

[프로젝트 배경](#1-프로젝트-배경-및-목적) · [서비스 소개](#2-서비스-소개) · [시스템 설계](#3-시스템-아키텍처) · [핵심 기능](#4-핵심-검증-알고리즘) · [QA](#5-소프트웨어-품질-검증-qa) · [결론](#6-프로젝트-결과-및-한계) · [기술 스택](#7-기술-스택-및-프로젝트-구조) · [실행](#키-없이-실행하기)

---

## 1. 프로젝트 배경 및 목적

### 1.1 개발 배경

생성형 AI는 질의응답, 정보 탐색 및 문서 작성 등 다양한 작업을 지원하지만, 답변의 표현이 자연스럽다는 사실만으로 내용의 정확성을 보장할 수는 없습니다. 사실과 다른 정보를 자신 있게 제시하거나, 설명과 인용 자체가 잘못되는 환각(Hallucination) 현상은 사용자가 오답을 사실로 받아들이게 할 수 있습니다.

미국 국립표준기술연구소(NIST) 역시 생성형 AI 위험관리 지침에서 이러한 현상을 Confabulation이라는 위험으로 분류합니다. [NIST AI 600-1, Generative Artificial Intelligence Profile, §2.2 (2024)](https://doi.org/10.6028/NIST.AI.600-1)

다른 AI에 동일한 질문을 던져 답변을 비교하는 방식도 활용할 수 있지만, **여러 모델의 합의 자체는 정답의 근거가 되지 않습니다.** 답변 간 차이가 발생했을 때 어떤 부분이 잘못되었는지 판별하려면 모델 외부의 검증 기준이 필요합니다.

### 1.2 문제 정의

| 문제 | 발생할 수 있는 영향 | TrustLens의 접근 |
| --- | --- | --- |
| AI 환각 및 계산 오류 | 사실과 다른 내용을 정답으로 수용 | 독립적인 계산·규칙 검증 |
| 모델별 답변 불일치 | 어느 답변을 신뢰해야 하는지 판단하기 어려움 | 주장 단위 비교 및 모순 확인 |
| 근거와 출처의 불명확성 | 판단 이유를 추적하거나 재검토하기 어려움 | 관련 문서 검색 및 근거 연결 |
| 검증 결과의 불확실성 | 근거 없는 답변도 확정적으로 해석될 위험 | 지지·반박·근거 부족 구분, 평가 불가 처리 |

### 1.3 프로젝트 목표

단순한 다중 AI 챗봇이 아니라 **답변 수집 → 주장 분리 → 근거 검증 → 결과 설명**까지 이어지는 검증 흐름을 구현하는 것을 목표로 했습니다.

```mermaid
flowchart LR
    A["AI 답변<br/>여러 모델의 주장"] --> B["검증 기준<br/>독립 계산 또는 문서 근거"]
    B --> C["판정<br/>지지 · 반박 · 근거 부족"]
    C --> D["설명 가능한 결과<br/>근거 · 점수 · 위험 · 답변"]
    classDef target fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    class B,C target
```

대회 이후에는 검증 시스템 자체의 오판을 줄이기 위해 서비스 구조를 정리하고 핵심 로직 테스트와 결함 회귀 검증을 보강했습니다.

## 2. 서비스 소개

### 2.1 주요 기능 및 사용자 흐름

| 기능 | 제공하는 정보 |
| --- | --- |
| 질문 분석 및 구체화 | 질문 유형, 검증 기준, 개선된 질문 |
| 다중 AI 답변 수집 | GPT·Claude·Gemini의 모델별 답변 |
| 주장 분석 및 검증 | 답변에 포함된 주장, 출처 모델, 지지·반박 판정 |
| 근거 검색 및 위험 분석 | 관련 문서, 근거 연결, 일치점·모순·위험 |
| 결과 확인 및 재분석 | 종합 신뢰도, 모델별 점수, 최종 답변, 분석 기록 |

| ① 질문 입력 | ② 분석 결과 |
| :---: | :---: |
| ![대회 당시 질문 입력 화면](assets/UI/01-home.png) | ![대회 당시 결과 요약 화면](assets/UI/04-result_summary.png) |

*해커톤 당시 서비스 화면입니다. 현재 Demo는 예시 질문 및 점수 표시가 일부 다릅니다.*

### 2.2 프로젝트 수행 범위

해커톤에서는 프론트엔드와 백엔드를 나눈 4인 팀으로 개발했습니다. 대회 후에는 포트폴리오를 위한 후속 개선으로 구조 정리, 테스트 실행 및 실패 분석, 커버리지 검토, CI 구축과 QA 산출물 정리를 진행했습니다.

- [해커톤 팀 역할 및 작업 기록](docs/archive/team-tasks.md)
- [리팩토링 과정 및 변경 이력](docs/refactoring-report.md#phase-2)

후속 코드·테스트·문서 작성에는 AI 도구를 활용했고, 프로젝트 소유자가 테스트를 실행하고 실패·커버리지·CI 결과를 확인했습니다. 팀 전체 구현을 개인 단독 성과로 집계하지 않았습니다.

## 3. 시스템 아키텍처

### 3.1 전체 시스템 구성

```mermaid
flowchart TD
    subgraph FE["Presentation · Next.js"]
        UI["질문 입력 / 분석 상태 / 결과 / 이력"]
    end
    subgraph BE["Application · FastAPI"]
        API["REST API"]
        Q["요청 검증 · 작업 접수"]
        PIPE["검증 파이프라인"]
        READ["진행 상태 · 결과 · 이력 조회"]
    end
    subgraph CORE["Verification · 핵심 서비스"]
        CLAIM["모델 답변 및 주장 통합"]
        DET["독립 계산·논리 검증"]
        SEARCH["문서 검색 · 임베딩 · 결합 검색"]
        JUDGE["근거 선정 및 의미 판정"]
        REVIEW["교차 검토 및 위험 분석"]
        SCORE["Trust Score · 최종 답변"]
    end
    subgraph EXT["External Providers · Real"]
        LLM["GPT / Claude / Gemini"]
        WEB["Tavily / OpenAI Embedding"]
    end
    DB[("SQLite Demo / PostgreSQL + pgvector")]
    UI <--> API
    API --> Q --> PIPE --> CLAIM
    API --> READ --> DB
    CLAIM -->|Real| LLM
    CLAIM --> DET
    CLAIM --> SEARCH
    SEARCH -->|Real| WEB
    SEARCH --> JUDGE
    DET --> REVIEW
    JUDGE --> REVIEW
    REVIEW --> SCORE --> DB
    classDef main fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    class DET,SEARCH,SCORE main
```

*파란색 서비스는 후속 QA에서 집중적으로 자동화 커버리지를 측정한 핵심 로직입니다. 외부 공급자 연결은 Real 모드에서만 사용합니다.*

### 3.2 설계 의사결정

| 설계 요소 | 선택 이유 |
| --- | --- |
| 주장 단위 검증 | 모델의 전체 답변을 일괄 판단하지 않고 검증 가능한 사실을 분리 |
| 비동기 백그라운드 작업 | 여러 답변 수집·검증 동안 접수와 진행 상태 조회를 분리 |
| 서비스 단위 모듈화 | 계산, 검색, 점수 로직을 각각 격리해 단위 테스트 가능 |
| Demo / Real 분리 | 외부 API 비용과 응답 변동에 의존하지 않고 재현 가능한 개발·검증 환경 제공 |
| 분석 ID 기반 저장 | 주장·근거·위험·점수·최종 결과를 같은 분석으로 추적 |

`FastAPI BackgroundTasks`로 실행을 분리하며, DB별 단일 서버 실행을 전제로 합니다. 독립된 작업 브로커나 다중 워커 구조는 아닙니다.

### 3.3 실행 모드

| 항목 | Demo (기본 실행·QA 환경) | Real (외부 서비스 연동) |
| --- | --- | --- |
| AI 응답 및 의미 판정 | 고정 샘플 | 외부 모델 호출 |
| 검색 자료 | 로컬 내장 문서 | Tavily |
| 임베딩 | 토큰 해시 기반 | OpenAI Embedding |
| DB 및 벡터 유사도 | SQLite · Python 계산 | PostgreSQL · pgvector |
| 독립 계산·검색 순위·점수·저장 | 실제 코드 실행 | 실제 코드 실행 |
| 검증 범위 | 자동화 테스트 수행 | 실제 통합 환경 미검증 |

Demo는 샘플 응답을 사용하지만 결과 화면의 모든 점수를 고정한 방식은 아닙니다. 계산, 검색 순위 및 신뢰도 산식은 입력된 데이터를 기반으로 실행합니다. 단, 샘플 응답을 실제 AI 품질의 비교 결과로 해석할 수 없습니다.

[상세 설계](docs/architecture.md) · [기능 요구사항](docs/requirements.md) · [API 계약](docs/api.md)

## 4. 핵심 검증 알고리즘

### 4.1 주장 추출 및 독립 검증 (Deterministic Verification)

모델의 답변을 검증 가능한 주장으로 나누고, 동일한 주장에는 출처 모델을 함께 기록합니다. 계산·논리·단위·진법처럼 독립적으로 답을 구할 수 있는 경우 허용된 연산으로 직접 계산해 주장과 비교합니다.

| 설명용 입력 | 독립 계산 | 주장 판정 |
| --- | --- | --- |
| GPT·Claude: `12 + 8 = 20` | 20 | 지지 (`verified`) |
| Gemini: `12 + 8 = 21` | 20 | 반박 (`contradicted`) |

*Demo의 답변 차이를 설명하기 위한 예시로 실제 모델의 성능을 비교한 실험이 아닙니다.*

수식이나 변환 요청이 지원 범위를 벗어나면 근거 부족 또는 검증 실패로 남겨, 확인할 수 없다는 사실을 오답이라고 단정하지 않습니다.

[결정적 검증 코드](backend/app/services/deterministic_verification.py)

### 4.2 문서 근거 검색 (Hybrid Search)

외부 자료가 필요한 주장에는 검색된 문서를 청크 단위로 분리하고 키워드 일치 점수와 벡터 유사도를 결합합니다.

```mermaid
flowchart LR
    Q["검색 질의"] --> K["키워드 일치 · 60%"]
    Q --> V["벡터 유사도 · 40%"]
    K --> H["후보 합집합 · 가중합"]
    V --> H
    H --> R["정렬 · 문서별 중복 제거"]
    R --> T["상위 후보 · 근거 검토"]
```

**Hybrid Score = 0.6 × Keyword Score + 0.4 × Vector Score**

예를 들어 키워드 점수가 0.8이고 벡터 점수가 0.5인 후보는 결합 점수 0.68을 얻습니다. 검색 순위가 높다고 주장이 곧바로 참인 것은 아니므로, 선정한 근거와 주장 사이의 관계를 추가로 판정합니다.

[결합 검색 코드](backend/app/services/hybrid_search.py)

### 4.3 Trust Score 2.0

주장의 중요도(핵심 2, 보조 1)를 반영해 검증 근거의 지지도와 출처 품질을 계산하고 위험을 감점합니다.

| 평가 요소 | 반영 방식 |
| --- | --- |
| 근거 지지도 E | 지지된 주장의 가중치 비율을 0~100점으로 환산 |
| 출처 품질 Q | 지지 근거의 출처 기준값을 주장 가중치로 평균 |
| 모순·일반 위험 | 영향 및 심각도에 따라 감점 |
| 평가 불가 | 지지 또는 반박 판정이 하나도 없는 경우 |

```mermaid
flowchart LR
    E["근거 지지도 · 85%"] --> B["기본점 B"]
    Q["출처 품질 · 15%"] --> B
    B --> R["모순 · 일반 위험 감점"]
    R --> S["0~100 점수 및 등급"]
```

**Trust Score = clamp(0.85 × E + 0.15 × Q − 위험 감점, 0, 100)**

종합 점수는 전체 추출 주장을 대상으로 하며, 모델별 점수는 해당 모델이 언급한 주장만 평가합니다. 모델의 합의 개수는 직접 가점하지 않습니다. 최종 답변은 검증된 주장과 근거를 활용해 생성 또는 조립합니다.

점수 가중치와 등급은 설명 가능한 시연을 위한 설계값이며, 실제 정답 확률이나 검증된 AI 정확도 지표가 아닙니다.

[점수 계산 코드](backend/app/services/trust_score_calculator.py) · [상세 산식 및 등급](docs/trust-score.md)

---

## 5. 소프트웨어 품질 검증 (QA)

AI의 답변을 검증하는 서비스에서 검증 로직 자체가 오판하면 잘못된 결과에 신뢰성을 부여할 수 있습니다. 따라서 답변 화면의 정상 동작뿐 아니라 **독립 계산의 정확성, 근거 후보 선정, 점수 산식 및 API 상태 전이**를 중점적으로 검증했습니다.

### 5.1 테스트 전략 및 설계

**위험 기반 검증 대상**

사용자에게 잘못된 답변이나 근거가 제시되는 위험을 우선해 테스트를 정리했습니다. 아래 전략은 실제 수행 기록을 기반으로 사후 재구성했습니다.

| 우선순위 | 품질 위험 | 적용한 테스트 기법 | 대표 검증 조건 |
| --- | --- | --- | --- |
| P1 · 계산·점수 | 오답을 정답으로 판단하거나 점수를 오해 | 동등 분할, 경계값, 판정 조합 | 큰 정수, 오차 허용 범위, 등급 경계, 평가 불가 |
| P2 · 근거 검색 | 부적합한 근거 선택·누락 | 경계값, 예외 추정, Mock | 차원 불일치, 0·음수 상한, 중복 문서, 동점 |
| P3 · API | 잘못된 상태·결과 조회 | 상태 전이, 정상·오류 시나리오 | 접수 → 완료 → 조회, 404·409·422, DB 장애 |

**테스트 구성 (pytest 수집 항목)**

| 테스트 대상 | 개수 | 주요 검증 내용 |
| --- | ---: | --- |
| Deterministic Verification | 95 | 연산, 논리, 단위·진법 변환, 비교 경계값 |
| Hybrid Search | 37 | 검색 점수, 정렬, 결과 제한 및 Mock 기반 DB 경로 |
| 별도 결함 회귀 | 4 | 단축 평가, 정수 정밀도, 진법, 차원 검사 |
| Trust Score Calculator | 24 | 근거 지지도, 출처 품질, 위험 감점과 평가 불가 |
| Demo API | 10 | 상태 조회, 요청 유효성, 작업 흐름 |
| **합계** | **170** | **테스트 파일 9개 · 테스트 함수 73개** |

BUG-004 회귀 케이스는 Hybrid Search 37건에 포함되어 있습니다.

### 5.2 결함 발견 및 개선 과정

#### 문제 ① 실행 환경에 따라 기존 테스트가 실패

처음 실행한 8개 테스트 중 2개가 실패했습니다. 응답 본문과 실행 환경을 확인해 제품 결함과 테스트 조건 문제를 구분했습니다.

| 관찰한 문제 | 원인 분석 | 해결 및 재검증 |
| --- | --- | --- |
| `KeyError: question_id` | Demo 미지원 질문에 API가 422를 반환했는데 성공 응답으로 가정 | 지원 질문으로 미완료 상태를 구성하고, 미지원 질문은 별도 422 테스트로 분리 |
| `pgvector_enabled` 검증 실패 | SQLite 환경에서도 pgvector가 활성화된다고 가정 | SQLite에 맞는 기대 결과로 수정하고 DB 연결 장애 시나리오 추가 |

이 두 건은 제품 결함 5건에 포함하지 않았습니다.

#### 문제 ② 정상 입력만으로는 발견하기 어려운 검증 로직 결함

경계값과 예외 조건을 확대하자 78개 중 5개가 실패했습니다. 실패 테스트를 유지한 채 제품 코드를 수정하고 같은 입력으로 다시 검증했습니다.

**대표 결함** — BUG-002: 서로 다른 정수가 같은 값으로 검증되는 문제

| 재현 입력 | 수정 전 | 수정 후 |
| --- | --- | --- |
| 독립 계산: `9007199254740992` | ❌ `verified` (잘못된 지지 판정) | ✅ `contradicted` (불일치 판정) |
| AI 주장: `9007199254740993` | 정수 차이 1이 사라짐 | 정수 차이 유지 |

```mermaid
flowchart TD
    I["독립 계산값과 AI 주장: 서로 다른 큰 정수"]
    I --> A["수정 전: float 변환"]
    I --> B["수정 후: Decimal 비교"]
    A --> C["정밀도 손실 · 같은 값으로 비교"]
    B --> D["원본 정수 정밀도 유지"]
    C --> E["verified · 오판"]
    D --> F["contradicted · 정상"]
    classDef bad fill:#FEE2E2,stroke:#B91C1C,color:#7F1D1D
    classDef good fill:#DCFCE7,stroke:#15803D,color:#14532D
    class C,E bad
    class D,F good
```

**사용자 영향:** 독립 계산이 틀린 AI 주장을 지지하는 근거로 기록될 수 있었습니다.  
**재현 및 수정 근거:** [회귀 테스트](backend/tests/test_known_defects.py#L16) · [제품 코드](backend/app/services/deterministic_verification.py#L239) · [TL-08](docs/requirements.md#tl-08-결정적-검증의-세부-판정-기준)

**발견한 제품 결함 5건**

| ID / 재현 조건 | 수정 전 (FAIL) | 근본 원인 → 해결 | 수정 후 (PASS) |
| --- | --- | --- | --- |
| [BUG-001](backend/tests/test_known_defects.py#L11)<br> `False and (1 / 0)` | ZeroDivisionError | 피연산자 선평가 → 순차 평가·단축 평가 | `False` 반환 |
| [BUG-002](backend/tests/test_known_defects.py#L16)<br> 큰 정수 비교 | `verified` | float 정밀도 손실 → Decimal 비교 | `contradicted` |
| [BUG-003](backend/tests/test_known_defects.py#L28)<br> 10.5의 이진수 변환 | 10으로 절삭 후 지지 | 소수점 절삭 → 변환 전 정수 여부 검사 | `weak_evidence` |
| [BUG-004](backend/tests/test_hybrid_search.py#L247)<br> `top_k=0` | 검색 결과 1건 | 결과 추가 후 상한 검사 → 검색 전에 검사 | 빈 목록 |
| [BUG-005](backend/tests/test_known_defects.py#L43)<br> 차원이 다른 벡터(영벡터 포함) | 유사도 0 | 영벡터 조기 반환 → 차원 검사 우선 | ValueError |

[전체 결함 보고서 및 수정 코드 위치 →](docs/qa/defect-report.md)

#### 문제 ③ 테스트 통과율만으로는 검증 범위를 알 수 없음

78개가 모두 통과했지만, 핵심 3개 모듈의 커버리지는 68%였습니다. 미실행 구문과 분기를 분석해 검색 후보·예외·계산 경계 조건을 보강했습니다.

```mermaid
flowchart LR
    A["초기 8건<br/>6 PASS · 2 FAIL"] --> B["결함 재현 78건<br/>73 PASS · 5 FAIL"]
    B --> C["제품 수정<br/>78 PASS · 0 FAIL"]
    C --> D["미실행 경로 보강<br/>170 PASS · 0 FAIL"]
    D --> E["CI 자동화<br/>커버리지 95% 기준"]
    classDef fail fill:#FEF3C7,stroke:#B45309,color:#78350F
    classDef pass fill:#DCFCE7,stroke:#15803D,color:#14532D
    class A,B fail
    class C,D,E pass
```

남은 미실행 구문 2개는 상위 함수에서 잘못된 온도 단위를 먼저 거부하는 구조의 내부 방어 경로입니다. 커버리지에서 임의로 제외하지 않았습니다.

### 5.3 지속적 통합 및 회귀 검증 자동화

**목표:** 수동으로 테스트를 실행하지 않아도 코드 변경 시 회귀 여부를 확인할 수 있는 환경 구축.

```mermaid
flowchart LR
    A["Push / Pull Request"] --> B["Ubuntu · Python 3.12<br/>Demo / SQLite"]
    B --> C["pytest + 구문·분기 측정"]
    C --> D{"테스트 성공<br/>커버리지 95% 이상?"}
    D -->|Yes| E["CI PASS"]
    D -->|No| F["CI FAIL"]
    C --> G["HTML 커버리지<br/>JUnit XML"]
```

| 실측 환경 | 테스트 결과 | 핵심 합산 커버리지 | pytest 실행 시간 |
| --- | --- | ---: | ---: |
| GitHub Actions · Linux | 170 passed / 0 failed | 99.24% | 1.27초 |
| 로컬 · Windows | 170 passed / 0 failed | 99.24% | 1.24초 |

    Required test coverage of 95% reached.
    Total coverage: 99.24%
    170 passed, 2 warnings in 1.27s

위 CI 로그는 소유자가 확인한 실행 기록입니다. 실행 시간은 전체 워크플로 시간이 아닌 pytest 구간입니다. 실제 결과는 [Actions 실행 목록](https://github.com/leekyuchan0215/deut-trustlens/actions/workflows/backend-ci.yml)에서 확인할 수 있습니다.

- `main`, `refactor/evidence-demo` push 및 `main` 대상 PR에서 자동 실행
- 선택 모듈 합산 커버리지 95% 미만 또는 테스트 실패 시 CI 실패
- HTML 커버리지·JUnit XML을 아티팩트로 30일 보관

[CI 설정 파일](.github/workflows/backend-ci.yml) · [상세 테스트 결과](docs/qa/test-summary-report.md)

### 5.4 테스트 결과 및 품질 개선 성과

| 자동화 테스트 | 결함 발견 및 수정 | 핵심 로직 커버리지 |
| :---: | :---: | :---: |
| **170 / 170 PASS** | **5건 발견 · 5건 수정** | **68% → 99.24%** |
| 실패 0건 | 5건 모두 회귀 테스트 통과 | 약 31%p 개선 |

**모듈별 커버리지 개선**

| 핵심 모듈 | 최초 측정 | 최종 측정 | 개선 폭 |
| --- | ---: | --- | ---: |
| 독립 계산·논리 검증 | `███████░░░` 70% | `██████████` **99%** | +29%p |
| 키워드·벡터 결합 검색 | `█████░░░░░` 53% | `██████████` **100%** | +47%p |
| 신뢰도 점수 계산 | `██████████` 100% | `██████████` **100%** | 유지 |
| **핵심 3개 모듈 종합** | **68%** | **99.24%** | **약 +31%p** |

> 측정 대상은 `deterministic_verification.py`, `hybrid_search.py`, `trust_score_calculator.py`의 구문·분기입니다. 전체 서비스 커버리지나 AI 답변 정확도를 뜻하지 않습니다. [측정 근거 및 실행 기록](docs/qa/test-summary-report.md)

### 5.5 QA 산출물

| 문서 | 확인할 수 있는 내용 |
| --- | --- |
| [Test Plan](docs/qa/test-plan.md) | 위험 기반 우선순위, 테스트 전략 및 완료 기준 |
| [Test Cases](docs/qa/test-cases.md) | 각 테스트의 입력값, 기대 결과, 실행 함수 |
| [RTM](docs/qa/rtm.md) | 요구사항 25개와 테스트·결함 간 추적 관계 |
| [Defect Report](docs/qa/defect-report.md) | 결함 5건의 재현 절차, 원인, 수정 및 회귀 결과 |
| [Test Summary Report](docs/qa/test-summary-report.md) | 단계별 성과, 커버리지, CI 실측과 잔존 위험 |

---

## 6. 프로젝트 결과 및 한계

### 6.1 수행 결과

| 초기 문제 | 개선 결과 |
| --- | --- |
| 자연스러운 AI 답변과 사실 여부를 구분하기 어려움 | 주장, 독립 계산, 문서 근거를 연결하는 검증 파이프라인 구현 |
| 외부 API를 사용할 수 없는 환경에서 재현이 어려움 | Demo 모드로 핵심 검증 파이프라인을 반복 실행할 수 있는 환경 구성 |
| 정상 입력 위주의 테스트에서 발견하기 어려운 결함 | 경계값·예외 테스트로 제품 결함 5건 재현 및 회귀 확인 |
| 테스트 변경 후 품질 저하를 상시 확인하기 어려움 | 170개 자동화 테스트 및 핵심 3개 모듈 95% 커버리지 기준 CI 적용 |

이번 프로젝트에서는 AI 답변에 대한 판단 근거를 명시하는 서비스 구조와, 그 판단을 수행하는 소프트웨어 자체의 품질을 함께 다뤘습니다. 백엔드 회귀 검증 범위를 수치화하고 결함 재현부터 수정 및 재검증까지 추적할 수 있도록 정리했습니다.

### 6.2 검증 한계 및 향후 개선 방향

| 항목 | 현재 상태 및 후속 과제 |
| --- | --- |
| 요구사항 검증 | 25개 중 부분 검증 15개, 미검증 10개. 전체 정상·예외·환경 조건을 충족한 요구사항은 0개 ([RTM](docs/qa/rtm.md)) |
| 실제 AI·검색 품질 | Demo의 샘플 응답·문서·의미 판정과 토큰 해시 임베딩 사용. 실제 외부 API와 답변 정확도는 미검증 |
| 통합 검증 | 실제 PostgreSQL·pgvector 및 브라우저 E2E 미검증. API 테스트 세션 내 DB 공유 개선 필요 |
| 코드 경고 | AnyIO 폐기 예정 API 및 Pydantic 타입 검증 관련 경고 2건 |
| 점수 해석 | 전체 추출 주장에 대한 종합점과 최종 답변의 평가 대상 차이를 명확히 표시할 필요 |

커버리지와 통과율은 선택한 로직과 Demo API의 회귀 검증 성과이지, 서비스 전체의 정확도나 무결성을 보장하지 않습니다. 점수 가중치와 등급도 사실일 확률을 나타내지 않는 프로젝트 설계값입니다.

로컬 단일 서버용으로 인증과 사용자별 기록 분리가 없습니다. 민감한 질문 입력과 외부 공개를 피하세요.

## 7. 기술 스택 및 프로젝트 구조

| 영역 | 사용 기술 | 적용 목적 |
| --- | --- | --- |
| Frontend | Next.js 16 · React 19 · TypeScript · Tailwind CSS | 질문 입력, 진행 상태, 분석 결과 UI |
| Backend | Python 3.12 · FastAPI · Pydantic · SQLAlchemy | REST API, 입력 검증, 분석 로직 및 데이터 관리 |
| Database | SQLite · PostgreSQL · pgvector · Alembic | Demo 저장소, Real 문서 검색 및 이력 관리 |
| AI / Search | OpenAI · Anthropic · Google Gemini · Tavily | 답변 생성 및 외부 근거 검색 |
| QA / CI | pytest · pytest-cov · coverage.py · GitHub Actions | 단위·API 테스트, 커버리지 측정 및 회귀 자동화 |

```text
deut-trustlens/
├── frontend/                 # Next.js UI 및 API Client
├── backend/
│   ├── app/
│   │   ├── agents/           # AI 작업별 에이전트
│   │   ├── routers/          # API 엔드포인트
│   │   ├── schemas/          # 요청·응답 계약
│   │   ├── db/               # DB 연결 및 초기화
│   │   ├── models/           # 데이터 모델
│   │   └── services/         # 검증·검색·점수·분석 흐름
│   ├── alembic/              # DB 마이그레이션
│   └── tests/                # 단위 테스트 및 API 테스트
├── docs/                     # 기술 명세 및 QA 산출물
├── assets/UI/                # 대회 당시 UI 기록
└── .github/workflows/        # Backend QA CI
```

[개발 환경 상세](docs/development.md)

---

## 키 없이 실행하기

Python 3.12와 Node.js 24, npm을 준비하세요. Windows PowerShell에서 **저장소 루트 기준**으로 두 터미널을 엽니다. 기본 설정은 SQLite Demo이며 `.env` 파일과 Docker가 필요 없습니다. 패키지 설치에는 네트워크가 필요합니다.

**1. 백엔드**

```powershell
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**2. 프론트엔드**

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

[홈](http://localhost:3000)에서 예시 질문을 선택하고 원문 또는 개선안을 확정하세요. [API 상태](http://127.0.0.1:8000/api/v1/health)와 [API 명세](http://127.0.0.1:8000/docs)도 확인할 수 있습니다. 종료는 각 터미널에서 Ctrl+C를 누릅니다. 재실행 시 각 폴더에서 마지막 명령만 실행합니다.

| Demo 질문 | 표시되는 기능 |
|---|---|
| 25 × 4는 얼마야? | 주장 통합과 독립 계산 |
| 12 + 8은 얼마인가요? | 답변 간 모순과 위험 |
| Python의 len 함수는 무엇을 반환하나요? | 키워드·벡터 결합 검색과 근거 판정 |
| 달빛 도서관의 이용 시간은? | 근거 부족과 평가 불가 |

## QA 실행

별도 PowerShell에서 저장소 루트부터 시작합니다. 위에서 만든 backend 가상환경을 사용합니다. 환경변수는 해당 터미널에만 적용하며 매번 임시 폴더에 새 SQLite 파일을 지정합니다.

```powershell
Set-Location backend
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-dev.txt
$env:APP_ENV = "test"
$env:USE_MOCK = "true"
$qa = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
$env:DATABASE_URL = "sqlite:///" + $qa.FullName.Replace('\', '/') + "/qa.sqlite3"
$env:COVERAGE_FILE = Join-Path $qa.FullName ".coverage"
& $python -m pytest --collect-only -q -p no:cacheprovider
& $python -m pytest -v -p no:cacheprovider `
  --cov=app.services.deterministic_verification `
  --cov=app.services.hybrid_search `
  --cov=app.services.trust_score_calculator `
  --cov-branch --cov-fail-under=95 --cov-report=term-missing
```
