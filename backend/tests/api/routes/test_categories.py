import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.db import get_engine
from app.main import app
from app.models import Card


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
    assert response.json() == {"detail": "입력값이 올바르지 않아요."}
    assert client.get("/categories").json() == []


def test_parent_must_exist(client):
    response = client.post("/categories", json={"name": "무대", "parent_id": 999})

    assert response.status_code == 404
    assert response.json() == {"detail": "상위 카테고리를 찾을 수 없어요."}
    assert client.get("/categories").json() == []


def test_token_is_required(client):
    response = TestClient(app).get("/categories")

    assert response.status_code == 401


def create(client, name, parent_id=None) -> dict:
    return client.post("/categories", json={"name": name, "parent_id": parent_id}).json()


def test_rename_category(client):
    category = create(client, "최애")

    response = client.patch(f"/categories/{category['id']}", json={"name": " 차애 "})

    assert response.status_code == 200
    assert response.json() == category | {"name": "차애"}
    assert client.get("/categories").json() == [response.json()]


def test_rename_needs_name(client):
    category = create(client, "최애")

    response = client.patch(f"/categories/{category['id']}", json={"name": "  "})

    assert response.status_code == 422
    assert client.get("/categories").json() == [category]


def test_delete_category_keeps_cards(client):
    category = create(client, "최애")
    with Session(get_engine()) as db:
        card = Card(card_type="link", scope="full", title="제목", source="기타",
                    category_id=category["id"])
        db.add(card)
        db.commit()
        card_id = card.id

    response = client.delete(f"/categories/{category['id']}")

    assert response.status_code == 204
    assert client.get("/categories").json() == []
    with Session(get_engine()) as db:
        assert db.get(Card, card_id).category_id is None


def test_cannot_delete_category_with_child(client):
    parent = create(client, "최애")
    child = create(client, "무대", parent["id"])

    response = client.delete(f"/categories/{parent['id']}")

    assert response.status_code == 409
    assert response.json() == {"detail": "하위 카테고리가 있어서 삭제할 수 없어요."}
    assert client.get("/categories").json() == [parent, child]


@pytest.mark.parametrize("method, body", [("patch", {"name": "이름"}), ("delete", None)])
def test_missing_category(client, method, body):
    response = client.request(method, "/categories/999", json=body)

    assert response.status_code == 404
    assert response.json() == {"detail": "카테고리를 찾을 수 없어요."}
