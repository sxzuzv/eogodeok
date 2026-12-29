import pytest
from fastapi.testclient import TestClient

from app.core.db import Base, get_engine
from app.main import app


@pytest.fixture
def client(monkeypatch):
    # 임시 DB에 테이블을 만들고, 토큰을 붙여 요청하는 클라이언트
    monkeypatch.setenv("EOGODEOK_TOKEN", "test-token")
    Base.metadata.create_all(get_engine())
    return TestClient(app, headers={"Authorization": "Bearer test-token"})
