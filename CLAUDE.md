# eogodeok

고능하게 덕질하고 싶은 나를 위한 맞춤형 덕질용 데스크톱 애플리케이션.
나는 작업 결과를 읽고 설명할 수 있을 때 커밋한다.

## 스택 · 폴더

- 폴더 구조는 FastAPI 공식 템플릿(https://github.com/fastapi/full-stack-fastapi-template)을 바탕으로 한다. 구조와 파일 나눔만 따르고, 스택은 ADR-003을 따른다
  - 템플릿에 있어도 가져오지 않는 것: SQLModel · PostgreSQL · 로그인(JWT) · 이메일 · Docker · Traefik · Tailwind · shadcn/ui · TanStack Router · `/api/v1` 접두사
- 구조 — Electron(셸)이 React 화면을 띄우고, FastAPI를 로컬 서버(sidecar)로 실행 · 종료한다. 나중에 FastAPI를 같은 코드로 원격 서버에 옮길 수 있어야 한다
  - 화면은 HTTP API로만 데이터를 다룬다. 카드 · 카테고리 · 첨부 이미지를 Electron 저장소나 IPC로 저장하거나 조회하지 않는다
  - IPC는 창 · 전역 단축키 · 클립보드 읽기 · 서버 주소와 토큰 전달에만 쓴다
- 서버 `backend/` — FastAPI · SQLAlchemy 2.0 · Pydantic v2 · Alembic · SQLite · pytest. 패키지는 `uv`
  - 앱 코드는 `backend/app/`에 두고, import는 `from app.…`로 쓴다. `tests/` · `alembic.ini` · `pyproject.toml`은 `backend/` 바로 아래에 둔다

    ```
    backend/
    ├── app/
    │   ├── main.py            # FastAPI 앱 생성, CORS, 라우터 연결
    │   ├── api/
    │   │   ├── main.py        # routes/의 라우터를 api_router 하나로 모음
    │   │   ├── deps.py        # SessionDep, 토큰 확인
    │   │   └── routes/        # cards.py, categories.py
    │   ├── core/
    │   │   ├── config.py      # Settings, get_settings()
    │   │   └── db.py          # Base, get_engine(), enable_sqlite_foreign_keys()
    │   ├── models.py          # SQLAlchemy 모델
    │   ├── schemas.py         # Pydantic 스키마
    │   ├── repositories/      # DB 접근: cards.py, categories.py
    │   └── alembic/           # env.py, versions/
    ├── tests/
    │   ├── conftest.py
    │   ├── api/routes/        # test_cards.py, test_categories.py
    │   └── repositories/
    ├── alembic.ini
    └── pyproject.toml
    ```

  - 새 API는 `api/routes/`에 파일을 만들고 `api/main.py`에 등록한다
  - DB 접근은 `repositories/`에 모은다. 라우트 함수에서 쿼리를 직접 쓰지 않는다
  - 설정은 `core/config.py`의 `Settings`(pydantic-settings)에 모으고, `get_settings()`로 꺼내 쓴다. DB 주소는 `database_url` 하나로 관리하고, 앱 데이터 폴더 `data_dir`은 Electron이 정해 넘긴다
  - 나중에 PostgreSQL로 옮길 수 있게 만든다. JSONB · 배열 타입 같은 PostgreSQL 전용 기능을 쓰지 않고, SQLite에만 필요한 처리는 SQLite일 때만 실행되게 나눈다
  - 응답 스키마는 `model_config = ConfigDict(from_attributes=True)`로 SQLAlchemy 객체를 바로 변환한다
  - 서버는 `127.0.0.1`에만 연다. 실행할 때마다 Electron이 만든 임의 토큰으로 요청을 확인한다. 토큰을 코드나 로그에 남기지 않는다
  - SQLite는 외래 키 검사가 기본으로 꺼져 있다. 연결할 때마다 켜는 `enable_sqlite_foreign_keys()`를 지우거나 우회하지 않는다
  - 테이블 구조는 Alembic 마이그레이션으로만 바꾼다. SQLite는 컬럼 변경에 제약이 있으니 `render_as_batch=True`를 쓴다
  - 명령은 모두 `backend/`에서 실행한다. 서버는 `uv run fastapi dev`, 마이그레이션 적용은 `uv run alembic upgrade head`
  - `pyproject.toml`의 `[tool.fastapi]`에 `entrypoint = "app.main:app"`, `alembic.ini`에 `script_location = app/alembic`을 둔다
  - DB 세션은 `api/deps.py`의 `SessionDep`으로 받는다(`db: SessionDep`)
  - CORS로 개발 중 프론트 주소 `http://localhost:5173`을 허용한다
- 프론트 `frontend/` — Electron · React · TypeScript(electron-vite) · react-router · Bootstrap 5 · bootstrap-icons
  - electron-vite의 세 폴더로 나누고, React 화면(`renderer`) 안쪽은 템플릿의 `frontend/src/` 나눔을 따른다

    ```
    frontend/
    ├── src/
    │   ├── main/              # 창, 전역 단축키, 클립보드, FastAPI 실행과 종료
    │   ├── preload/           # 화면에 열어 줄 기능
    │   └── renderer/
    │       ├── index.html
    │       └── src/
    │           ├── main.tsx
    │           ├── App.tsx        # 화면 경로(react-router)
    │           ├── routes/        # 화면(페이지)
    │           ├── components/    # 기능별 폴더: Cards/, Categories/, Common/
    │           ├── hooks/         # Context · Provider · 훅을 한 파일에
    │           └── lib/           # api.ts, 공용 함수
    ├── electron.vite.config.ts
    └── package.json
    ```

  - 컴포넌트는 기능별 폴더에 둔다(`components/Cards/AddCard.tsx`). 두 기능 이상이 같이 쓰면 `components/Common/`으로 옮긴다
  - 서버 요청은 `lib/api.ts`의 `api(path, options)` 한 곳에서 한다: Electron에게 받은 서버 주소와 토큰을 붙여 `fetch`하고, 실패하면 `detail`을 오류로 던진다. 포트는 실행할 때마다 빈 포트로 정해지니 주소를 코드에 적지 않는다
  - 앱을 끄면 FastAPI 프로세스도 함께 종료되어야 한다. 서버가 뜨는 데 1~3초 걸릴 수 있으니 준비될 때까지 화면에서 기다린다
  - macOS와 Windows에서 모두 동작하게 쓴다. 단축키는 `CommandOrControl`로 적고, 파일 경로를 문자열로 이어 붙이지 않는다
  - `any`를 쓰지 않는다. API 응답 타입은 서버의 Pydantic 스키마와 맞춘다
  - 새로 쓰는 화면 코드는 문자열을 작은따옴표 `'…'`로, 줄 끝 세미콜론 없이 쓴다. JSX 속성은 큰따옴표(`className="…"`). 이미 있는 파일을 고칠 때는 그 파일 모양을 따른다
- 패키징(electron-builder · PyInstaller)은 배포할 때 한다. 미리 설정하지 않는다
- 로그인은 없다. 혼자 쓰는 앱이다

## 데이터

- 용어 — 저장되는 단위는 **카드**(`card`), 담는 행위는 **아카이빙**. 경로 · 테이블 · 변수 이름에 `archive`를 쓰지 않는다
- API 경로는 `/cards` · `/categories`. `/api/v1` 같은 접두사를 붙이지 않는다
- 카드 종류 `card_type` — `link` 영상·웹사이트 · `image` 이미지
- 저장 범위 `scope`(문서의 '아카이빙 유형') — `clip` 구간 · `full` 전체. 이미지 카드는 `null`
  - `clip`은 유튜브만 된다. X · 인스타그램 · 그 외 사이트는 `full`
- 구간 시간은 `start_ms` · `end_ms`(밀리초 정수). `clip`일 때만 값이 있다
  - `start_ms < end_ms`가 아니면 저장하지 않는다. 1분을 넘는 구간은 프론트에서 안내만 하고 저장은 허용한다
- 출처는 서버가 링크를 보고 정한다: YouTube · X · Instagram · 기타. 이미지 카드의 출처는 직접 입력하고, 비우면 '이미지'
- 제목이 비어 있으면 `출처 · 저장 날짜`(예: `YouTube · 2026-12-18`)로 저장한다. 링크에서 제목을 못 가져와도 저장은 막지 않는다
- 카드의 '메모'와 '내용'은 같은 것이다. '내용'(`content`)으로 통일한다
- 카테고리는 하위 카테고리를 가질 수 있다(`parent_id`)
- 영상 카드는 링크 · 유튜브 영상 ID(`youtube_video_id`) · 구간 시간만 저장한다. 영상을 내려받거나 자르지 않는다
  - `youtube_video_id`는 서버가 링크에서 뽑는다. 유튜브 영상이 아니면 `null`이고, `null`이면 `clip`으로 저장하지 않는다
  - 구간 선택과 재생은 YouTube IFrame Player API로 한다(`getDuration()` · `getCurrentTime()` · `seekTo()`)
  - 원본이 삭제되거나 비공개가 되어도 카드와 첨부 이미지는 남긴다
  - yt-dlp · gallery-dl을 어디에 쓸지는 TBD. 쓰게 되더라도 로컬 전용 기능으로 분리한다
- 앱 데이터 폴더의 위치는 설정값 `settings.data_dir`에서 읽는다(폴더 이름이 아니다). 개발 중에는 `backend/data/`, 설치한 앱에서는 Electron이 넘긴 경로다. 코드에 폴더 경로를 직접 적지 않는다
- 첨부 이미지는 앱 데이터 폴더의 `images/`에 파일로 두고, DB에는 앱 데이터 폴더 기준 상대 경로만 저장한다(예: `images/3f2a.png`)
- DB 파일 · 첨부 이미지 · `.env`는 git에 올리지 않는다. 내가 모은 카드가 들어 있는 DB 파일은 지우거나 새로 만들지 않는다

## 확인하는 법

- 기능과 화면은 `docs/`의 문서를 따른다. 작업과 관련된 문서를 먼저 읽는다
  - `01-planning.md` 기획 · `02-requirements.md` 요구사항 · `03-user-flow.md` 유저 플로우 · `04-screen-spec.md` 화면 설계 · `decisions/` 결정 기록(ADR)
  - `TBD`로 적힌 것은 마음대로 정하지 않고 먼저 묻는다. 문서끼리 내용이 다를 때도 묻는다
  - '나중에 검토할 것'에 있는 기능은 미리 만들지 않는다
- 서버를 고치면 `backend/`에서 `uv run pytest -q` — 모두 통과해야 끝이다
- 테스트 하나만: `uv run pytest -q tests/api/routes/test_cards.py`
- 테스트 폴더는 `app/`과 같은 모양으로 둔다(`app/api/routes/cards.py` → `tests/api/routes/test_cards.py`)
- API를 추가하거나 바꾸면 테스트도 함께 쓴다. 성공하는 경우와 막아야 하는 경우를 모두 확인한다
- 테스트는 임시 SQLite DB와 임시 `data_dir`로 돌린다. 실제 앱 데이터를 건드리지 않는다. 테스트 DB에서도 외래 키 검사를 켠다
- 테스트에서 유튜브 · X · 인스타그램에 실제로 요청하지 않는다. 제목 가져오기 같은 외부 요청은 가짜 응답으로 바꾼다
- 결정 기록(ADR)과 다르게 만들어야 할 이유가 생기면 코드부터 바꾸지 말고 먼저 묻는다
- 프론트에는 테스트가 없다. 프론트를 바꾸면 타입 검사를 통과시키고, 앱 창에서 무엇을 보면 되는지 알려 준다

## 하지 말 것

- 위 스택 밖의 새 패키지가 필요하면(`uv add` · `npm install`) 먼저 묻는다
- 이 폴더(`eogodeok/`) 밖의 파일은 읽지도 고치지도 않는다
- 서버 · 프론트를 띄워 확인했으면 끝내기 전에 종료한다. 다른 프로그램까지 종료하는 명령(`pkill` 등)은 쓰지 않는다
- 프론트에 보이는 글과 서버 에러 메시지(`detail`)는 한국어로 작성한다

## 나와 일하는 법
- 여러 파일을 바꾸는 작업은 시작하기 전에 커밋 단위로 나눈 계획을 먼저 보여준다
- 한 번에 커밋 하나 분량만 작업한다. 한 문장으로 설명되는 크기로 나누고, BE와 FE는 섞지 않는다
- 커밋 하나 분량이 끝나면 멈추고 아래 형식으로 알린다. 내가 커밋했다고 하기 전에는 다음 작업을 시작하지 않는다
  1. 한 일: 바꾼 파일과 이유
  2. 알아둘 점: 내가 설명할 수 있어야 하는 핵심 코드나 개념
  3. 확인: 실행한 테스트 결과, 직접 확인할 방법
  4. 커밋: 바로 실행할 수 있는 `git add` · `git commit` 명령. 메시지는 한국어로 쓴다(`feat(cards): 카드 생성 API 추가`)
- 커밋은 내가 한다. add · commit · push를 실행하지 않는다
- 시키지 않은 기능 추가나 리팩터링은 하지 않고, 필요해 보이면 제안만 한다