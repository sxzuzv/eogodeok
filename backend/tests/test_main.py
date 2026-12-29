from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def preflight(origin: str):
    # 브라우저가 실제 요청 전에 "보내도 되나요?" 하고 묻는 요청
    return client.options(
        "/cards",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )


def test_cors_allows_dev_frontend():
    response = preflight("http://localhost:5173")

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_blocks_other_origin():
    response = preflight("http://example.com")

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
