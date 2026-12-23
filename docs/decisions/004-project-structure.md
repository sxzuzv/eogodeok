# ADR-004. 폴더 구조: FastAPI 공식 풀스택 템플릿을 바탕으로 한다

- **작성일**: 2026-12-23
- **관련 핵심 기능**: 프로젝트 전체

<br>

## 배경

- ADR-003에서 Electron + React + FastAPI로 스택을 정했지만, 코드를 어떤 폴더에 나눠 둘지는 정하지 않았다.
- 처음에는 `backend/` 바로 아래에 파일을 모두 두는 구조를 생각했다. 단순하지만 앱 코드와 테스트, 마이그레이션, 설정 파일이 한곳에 섞인다.
- 카드·카테고리 API를 본격적으로 만들기 전에 기준을 정해야, 나중에 파일을 옮기고 import를 고치는 일을 줄일 수 있다.

<br>

## 결정

FastAPI 공식 조직이 관리하는 full-stack-fastapi-template의 **폴더 구조와 파일 나눔만** 따른다.
템플릿을 복제해서 시작하지 않고, 스택은 ADR-003을 그대로 유지한다.

### 구조

```
eogodeok/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI 앱 생성, CORS, 라우터 연결
│   │   ├── api/
│   │   │   ├── main.py        # 라우터를 하나로 모음
│   │   │   ├── deps.py        # DB 세션, 토큰 확인
│   │   │   └── routes/        # cards.py, categories.py
│   │   ├── core/              # config.py(설정), db.py(DB 연결)
│   │   ├── models.py          # SQLAlchemy 모델
│   │   ├── schemas.py         # Pydantic 스키마
│   │   ├── repositories/      # DB 접근
│   │   └── alembic/           # 마이그레이션
│   └── tests/                 # app/과 같은 모양
├── frontend/
│   └── src/
│       ├── main/              # Electron: 창, 단축키, 클립보드, FastAPI 실행·종료
│       ├── preload/           # 화면에 열어 줄 기능
│       └── renderer/src/      # React: routes, components, hooks, lib
└── docs/
```

### 템플릿과 다르게 하는 것

| 영역 | 템플릿 | 어고덕 | 이유 |
|---|---|---|---|
| 모델 | SQLModel, `models.py`에 스키마까지 함께 | `models.py`와 `schemas.py`로 분리 | SQLAlchemy + Pydantic을 쓴다 (ADR-003) |
| DB 접근 | `crud.py` 한 파일과 라우트 함수 | `repositories/` | 저장소 계층 한 곳에 모은다 (ADR-003) |
| API 경로 | `/api/v1` 접두사 | 접두사 없음 | ADR-003의 원칙 |
| 프론트 | 웹 앱 (Vite) | `main` / `preload` / `renderer` | Electron 앱이다. `renderer` 안쪽만 템플릿을 따른다 |

### 가져오지 않는 것

- **로그인(JWT)·이메일**: 혼자 쓰는 로컬 앱이라 사용자 계정이 없다. 로컬 서버 요청은 ADR-003의 임의 토큰으로 확인한다.
- **PostgreSQL·Docker·Traefik**: 지금은 SQLite를 쓰고 서버를 배포하지 않는다. 원격 서버로 옮길 때 다시 검토한다.
- **Tailwind·shadcn/ui·TanStack Router**: 화면 라이브러리는 이 결정의 범위가 아니다.

<br>

## 이유

- **검증된 기준이 있다.** 폴더를 어떻게 나눌지 매번 고민하는 대신 공식 예제를 기준으로 삼을 수 있다.
- **앱 코드가 `app/` 안에 모인다.** 테스트·설정 파일과 분리되고, 배포할 코드가 어디까지인지 분명해진다.
- **파일의 위치를 예상할 수 있다.** 새 API는 `api/routes/`, DB 접근은 `repositories/`, 테스트는 `app/`과 같은 경로에 둔다.
- **원격 서버로 옮기기 쉽다.** 템플릿의 구조는 웹 서버로 배포하는 것을 전제로 하므로, 나중에 FastAPI를 옮길 때 폴더를 다시 나누지 않아도 된다.

<br>

## 검토한 다른 방법

| 방법 | 선택하지 않은 이유 |
|---|---|
| `backend/` 바로 아래에 모두 두기 | 가장 단순하지만 앱 코드와 테스트·설정 파일이 섞이고, 파일이 늘수록 찾기 어렵다 |
| 템플릿을 그대로 복제하기 | 로그인·이메일·Docker 등 쓰지 않는 코드를 지우는 일이 더 크고, 스택도 ADR-003과 다르다 |


<br>

## 지킬 원칙

- 앱 코드는 `backend/app/` 아래에만 두고x, import는 `from app.…`로 쓴다.
- 새 API는 `api/routes/`에 파일을 만들고 `api/main.py`에 등록한다.
- 라우트 함수에서 쿼리를 직접 쓰지 않는다. DB 접근은 `repositories/`를 거친다.
- 테스트는 `app/`과 같은 모양의 경로에 둔다. (`app/api/routes/cards.py` → `tests/api/routes/test_cards.py`)
- 프론트 컴포넌트는 기능별 폴더(`Cards/`, `Categories/`)에 두고, 두 기능 이상이 쓰면 `Common/`으로 옮긴다.
- 템플릿에 있다는 이유만으로 기능이나 패키지를 추가하지 않는다.
ß
<br>

## 관련 문서

- ADR-001. 데스크톱 앱
- ADR-003. 기술 스택
- full-stack-fastapi-template