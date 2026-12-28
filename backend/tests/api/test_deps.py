from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.deps import SessionDep


def test_session_dep_gives_working_session():
    app = FastAPI()

    @app.get("/check")
    def check(db: SessionDep) -> int:
        return db.execute(text("PRAGMA foreign_keys")).scalar_one()

    response = TestClient(app).get("/check")

    assert response.status_code == 200
    assert response.json() == 1
