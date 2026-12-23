# ADR-003. 기술 스택: Electron + React + FastAPI, SQLite + SQLAlchemy

- **작성일**: 2026-12-08
- **관련 핵심 기능**: ❶ 클릭 몇 번에 분류 + 보고 싶은 걸 바로 보기 · ❷ 정확히 원하는 구간만 아카이빙

## 배경

- [ADR-001](./001-desktop-app.md)에서 데스크톱 앱으로 만들기로 했다.
- 주력 기술 스택은 **React, FastAPI, Python**이고, 서버와 DB는 **PostgreSQL + SQLAlchemy + Pydantic** 조합으로 개발해 왔다.
- 지금은 나 혼자 macOS에서 쓰지만, **다른 OS 사용자와 사용자 유입 가능성**을 열어 두고 싶다.

<br> 

## 결정

| 영역 | 선택 |
|---|---|
| 데스크톱 셸 | **Electron** |
| 프론트엔드 | **React + TypeScript** (electron-vite) |
| 백엔드 | **FastAPI** (Python, uv로 의존성 관리) |
| DB | 로컬: **SQLite** / 원격 서버 전환 시: **PostgreSQL** |
| ORM | **SQLAlchemy 2.0** |
| API 스키마 | **Pydantic v2** |
| 마이그레이션 | **Alembic** |
| 패키징 | electron-builder + PyInstaller (배포할 때 진행) |

<br> 

### 구조

```
Electron (셸)
 ├─ main: 창, 전역 단축키, 클립보드, FastAPI 프로세스 실행·종료
 └─ renderer: React + TypeScript
        │  HTTP (http://127.0.0.1:<빈 포트>)
        ▼
FastAPI (로컬 sidecar)
 ├─ 카테고리·카드 CRUD, 링크 분석, 제목·썸네일 가져오기
 ├─ (로컬 전용) yt-dlp / gallery-dl 다운로드
 └─ SQLAlchemy 2.0 → SQLite
```

- FastAPI는 지금은 **PC 안에서 도는 로컬 서버(sidecar)** 로 실행하고, 사용자가 늘면 **같은 코드를 원격 서버로 옮긴다.**
- **React는 HTTP API로만 데이터를 다룬다.** Electron의 저장소나 IPC로 데이터를 주고받지 않는다.

<br> 

## 트레이드오프

- **Python 실행 파일 패키징과 프로세스 관리 부담**이 생긴다. 포트 충돌, 1~3초 시작 지연, Windows 백신 오탐 가능성이 있다.
- **앱 용량이 커진다.** Chromium(Electron)과 Python 실행 파일을 함께 담는다. Tauri보다 훨씬 무겁다.
- **SQLite와 PostgreSQL은 완전히 같지 않다.** SQLite는 타입 검사가 느슨하고 컬럼 변경(ALTER)이 제한적이라, 전환할 때 오류가 드러날 수 있다.
- **필드를 두 번 쓴다.** SQLAlchemy 모델과 Pydantic 스키마에 비슷한 필드를 각각 정의해야 한다.

<br> 

## 지킬 원칙

- **DB 연결 주소는 설정 하나로 관리**해서 `sqlite:///...` → `postgresql://...` 전환이 주소 변경으로 끝나게 한다.
- **PostgreSQL 전용 기능(JSONB, 배열 타입 등)은 쓰지 않는다.**
- Alembic은 SQLite를 위해 **`render_as_batch=True`** 를 켠다.
- Pydantic 스키마는 **`model_config = ConfigDict(from_attributes=True)`** 로 SQLAlchemy 객체를 바로 변환한다.
- DB 접근은 **저장소 계층(repository) 한 곳**에 모은다.
- API 경로는 **`/cards`처럼 접두사(`/api/v1` 등) 없이** RESTful하게 만든다.
- FastAPI는 **`127.0.0.1`에만 바인딩**하고, 실행마다 만든 임의 토큰으로 요청을 확인한다.
- 데이터 폴더 경로는 **Electron이 정해 FastAPI에 넘긴다.**

<br> 

## 관련 문서

- [ADR-001. 데스크톱 앱](./001-platform.md)
- [ADR-002. 아카이빙 방식](./002-archiving.md)
- [02. 요구사항](../02-requirements.md)