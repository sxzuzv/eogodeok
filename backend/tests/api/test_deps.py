import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.deps import SessionDep
from app.api.main import api_router


def test_session_dep_gives_working_session():
    app = FastAPI()

    @app.get("/check")
    def check(db: SessionDep) -> int:
        return db.execute(text("PRAGMA foreign_keys")).scalar_one()

    response = TestClient(app).get("/check")

    assert response.status_code == 200
    assert response.json() == 1


def token_client() -> TestClient:
    # api_router와 같은 확인 절차를 거치는 시험용 API
    routes = APIRouter()

    @routes.get("/check")
    def check() -> str:
        return "ok"

    router = APIRouter(dependencies=api_router.dependencies)
    router.include_router(routes)
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_correct_token_is_allowed(monkeypatch):
    monkeypatch.setenv("EOGODEOK_TOKEN", "test-token")

    response = token_client().get("/check", headers={"Authorization": "Bearer test-token"})

    assert response.status_code == 200


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Bearer wrong"}, {"Authorization": "test-token"}],
)
def test_missing_or_wrong_token_is_blocked(monkeypatch, headers):
    monkeypatch.setenv("EOGODEOK_TOKEN", "test-token")

    response = token_client().get("/check", headers=headers)

    assert response.status_code == 401
    assert response.json() == {"detail": "인증에 실패했어요."}


def test_blocked_when_server_has_no_token():
    response = token_client().get("/check", headers={"Authorization": "Bearer anything"})

    assert response.status_code == 401
