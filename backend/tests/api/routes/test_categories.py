import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_create_and_list_categories(client):
    parent = client.post("/categories", json={"name": "  최애  "})
    child = client.post(
        "/categories", json={"name": "무대", "parent_id": parent.json()["id"]}
    )

    assert parent.status_code == 201
    assert parent.json()["name"] == "최애"
    assert parent.json()["parent_id"] is None
    assert child.status_code == 201
    assert client.get("/categories").json() == [parent.json(), child.json()]


@pytest.mark.parametrize("body", [{}, {"name": ""}, {"name": "   "}])
def test_name_is_required(client, body):
    response = client.post("/categories", json=body)

    assert response.status_code == 422
    assert response.json() == {"detail": "입력값이 올바르지 않아요"}
    assert client.get("/categories").json() == []


def test_parent_must_exist(client):
    response = client.post("/categories", json={"name": "무대", "parent_id": 999})

    assert response.status_code == 404
    assert response.json() == {"detail": "상위 카테고리를 찾을 수 없어요"}
    assert client.get("/categories").json() == []


def test_token_is_required(client):
    response = TestClient(app).get("/categories")

    assert response.status_code == 401
