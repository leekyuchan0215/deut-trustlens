# 개발 환경과 실행

[Windows 기본 실행](../README.md#키-없이-실행하기) · [데이터 구조](architecture.md#데이터와-운영-경계) · [검증 범위](refactoring-report.md#phase-2)

## 로컬 환경

Python 3.12, Node.js 24와 npm을 기준으로 한다. Python 3.12 문법을 사용하므로 Windows에서 `py -0p`로 등록 상태를 확인한다. 런처가 없으면 `python --version`이 3.12인지 확인한 후 `python -m venv .venv`를 사용한다. pip와 venv 모듈을 포함한 일반 Python 배포판이 필요하다. PowerShell 실행 정책 변경이나 가상환경 활성화는 필요 없다.

macOS와 Linux의 경우 backend 폴더에서 다음 명령을 사용한다.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

별도 터미널의 frontend 폴더에서 `npm ci` 후 `npm run dev`를 실행한다. 프로덕션 모드는 개발 서버를 먼저 종료하고 `npm run build` 후 `npm start`로 실행한다. Windows에서는 `npm.cmd`를 사용할 수 있다. 기본 포트는 웹 3000, API 8000이다. 웹은 같은 출처의 /api 요청을 백엔드에 전달한다.

SQLite 파일은 backend에서 실행하면 `backend/demo.sqlite3`에 생성된다. 동일 DB에 한 서버만 실행한다. 백엔드를 재시작하면 중단된 작업은 실패로 기록된다. 이력에서 재분석할 수 있다. 잠금 파일은 서버 종료 후 남을 수 있으며 파일 존재 여부로 실행 상태를 판정하지 않는다. 실행 중 삭제하지 않는다. 이전 버전 서버는 먼저 종료한다.

## Docker Compose

Docker와 Compose 플러그인이 필요하다. 기존 DB 볼륨과 포트 사용 여부를 확인한다. 루트에서 `docker compose up --build`로 PostgreSQL 16 + pgvector → Alembic과 FastAPI → Next.js 순서로 시작한다. 이 구성은 `USE_MOCK=true`로 고정된 Demo다. 컨테이너 내부 웹 프록시 주소는 `http://backend:8000`이다. `docker compose down`으로 종료하고 `docker compose up`으로 재실행한다. 소스 변경 시 재빌드한다. 기존 볼륨을 초기화할 필요가 없다.

<a id="real"></a>
## Real

실제 질문과 자료가 외부에 전송되고 비용이 발생할 수 있다. 로컬 Demo와 Compose의 웹·API가 실행 중이면 먼저 종료한다.

1. 루트에서 `docker compose up -d postgres`로 DB만 실행한다. `docker compose ps`에서 정상 상태를 확인한다. 별도 PostgreSQL을 사용한다면 vector 및 pgcrypto 확장을 설치할 권한이 필요하다.
2. backend 폴더에서 기존 `.env`가 없을 때만 `Copy-Item .env.example .env`로 생성한다. `USE_MOCK=false`와 PostgreSQL 접속 주소를 설정한다. Compose 개발용 기본값은 `postgresql+psycopg://trustlens:trustlens@localhost:5432/trustlens`다. 다른 환경에서는 해당 환경용 접속 정보를 사용한다.
3. 아래의 필수 공급자 설정과 사용 가능한 모델명을 로컬 환경에 설정한다. 백엔드에서 `.\.venv\Scripts\python.exe -m alembic upgrade head`로 마이그레이션한 뒤 README의 API와 웹을 실행한다. SQLite에 Alembic을 적용하지 않는다.
4. 종료할 때는 웹·API를 먼저 종료하고 루트에서 `docker compose stop postgres`를 실행한다. DB를 다시 기동한 뒤 API와 웹을 시작한다.

## 환경변수

[백엔드 예시](../backend/.env.example)와 [웹 예시](../frontend/.env.example)를 참고한다. 실제 인증 정보는 커밋하지 않는다. 백엔드 설정 변경 후 재시작한다. 프록시와 공개 주소는 웹 빌드 전에 설정한다.

| 설정 | 역할 |
|---|---|
| APP_ENV, USE_MOCK, DATABASE_URL | 환경 표시, Demo 선택, 연결 주소. 기본 development, true, sqlite:///./demo.sqlite3 |
| FRONTEND_ORIGIN | 직접 요청 시 허용되는 출처. 기본 http://localhost:3000 |
| OPENAI_API_KEY, TAVILY_API_KEY | Real에서 필수. GPT·임베딩 및 웹 검색 |
| ANTHROPIC_API_KEY, GEMINI_API_KEY | Claude·Gemini 직접 연결. 직접 키가 없으면 OPENROUTER_API_KEY 설정으로 대체 가능 |
| OPENAI_CHAT_MODEL, CLAUDE_MODEL, GEMINI_MODEL | 답변 모델. OpenRouter는 OPENROUTER_CLAUDE_MODEL, OPENROUTER_GEMINI_MODEL 사용 |
| JUDGE_PROVIDER, JUDGE_MODEL | gpt, claude, gemini, openrouter 중 선택. 미지정 시 GPT 우선 |
| OPENAI_EMBEDDING_MODEL | 기본 text-embedding-3-small. 1536차원 출력 필요 |
| PROVIDER_TIMEOUT_SECONDS, PROVIDER_MAX_RETRIES | 요청당 기본 45초와 재시도 2회. 작업 전체 만료 시간이 아니다 |
| PIPELINE_FAST_MODE | 기본 false. 검색 범위를 줄이고 최종 재검토를 생략한다 |
| API_INTERNAL_URL, NEXT_PUBLIC_API_BASE_URL | 웹 프록시의 전달 대상, 브라우저 직접 연결 주소. 기본 전달 대상은 http://127.0.0.1:8000이며 공개 주소는 비워 둔다 |

## 개발용 검사

backend에서 `python -m compileall -q app alembic`, `ruff check app`, `ruff format --check app`을 사용한다. Ruff는 별도 개발 도구다. 기존 `python -m pytest -q` 실행은 기록을 생성하므로 Demo로 설정하고 분리된 DB를 사용한다. frontend에서는 `npm run lint`, `npx tsc --noEmit`과 `npm run build`를 사용한다. 이번 작업의 실측 결과와 실행하지 않은 항목은 개선 보고서에 있다.
