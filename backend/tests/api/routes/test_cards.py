from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_engine
from app.main import app
from app.models import Card

VIDEO = "dQw4w9WgXcQ"
YOUTUBE = f"https://youtu.be/{VIDEO}"

CLIP = {
    "card_type": "link",
    "url": YOUTUBE,
    "scope": "clip",
    "start_ms": 1000,
    "end_ms": 2000,
}
FULL = {"card_type": "link", "url": "https://x.com/user/status/1", "scope": "full"}


def count_cards() -> int:
    with Session(get_engine()) as db:
        return db.scalar(select(func.count()).select_from(Card))


def test_create_clip_card(client):
    category = client.post("/categories", json={"name": "최애"}).json()
    body = CLIP | {
        "url": f"  {YOUTUBE}  ",
        "title": "  엔딩 요정  ",
        "content": "2절 끝",
        "category_id": category["id"],
    }

    response = client.post("/cards", json=body)

    assert response.status_code == 201
    card = response.json()
    created_at = datetime.fromisoformat(card.pop("created_at"))
    assert created_at.utcoffset() == timedelta(0)
    assert card.pop("id") > 0
    assert card == body | {
        "url": YOUTUBE,
        "title": "엔딩 요정",
        "source": "YouTube",
        "youtube_video_id": VIDEO,
    }
    assert count_cards() == 1


def test_create_full_card_with_default_title(client):
    response = client.post("/cards", json=FULL | {"title": "   "})

    assert response.status_code == 201
    card = response.json()
    assert card["title"] == f"X · {date.today().isoformat()}"
    assert card["source"] == "X"
    assert card["content"] == ""
    assert card["youtube_video_id"] is None
    assert card["start_ms"] is None
    assert card["end_ms"] is None
    assert card["category_id"] is None


def test_clip_longer_than_a_minute_is_allowed(client):
    response = client.post("/cards", json=CLIP | {"end_ms": 600_000})

    assert response.status_code == 201


@pytest.mark.parametrize(
    "body, detail",
    [
        (FULL | {"url": "안녕"}, "링크 형식이 올바르지 않아요."),
        (FULL | {"url": ""}, "링크 형식이 올바르지 않아요."),
        (CLIP | {"url": FULL["url"]}, "유튜브 영상 링크만 구간으로 저장할 수 있어요."),
        (
            CLIP | {"url": "https://www.youtube.com/@channel"},
            "유튜브 영상 링크만 구간으로 저장할 수 있어요.",
        ),
        (CLIP | {"start_ms": None}, "구간의 시작과 끝 시간을 입력해 주세요."),
        (CLIP | {"end_ms": None}, "구간의 시작과 끝 시간을 입력해 주세요."),
        (CLIP | {"end_ms": 1000}, "시작 시간은 끝 시간보다 앞서야 해요."),
        (CLIP | {"end_ms": 500}, "시작 시간은 끝 시간보다 앞서야 해요."),
        (FULL | {"start_ms": 0}, "전체 저장에는 구간 시간을 넣을 수 없어요."),
        (FULL | {"end_ms": 1000}, "전체 저장에는 구간 시간을 넣을 수 없어요."),
        (FULL | {"card_type": "image"}, "입력값이 올바르지 않아요."),
        (FULL | {"scope": None}, "입력값이 올바르지 않아요."),
        (CLIP | {"start_ms": -1}, "입력값이 올바르지 않아요."),
        (CLIP | {"end_ms": 2**31}, "입력값이 올바르지 않아요."),
        ({"card_type": "link", "scope": "full"}, "입력값이 올바르지 않아요."),
    ],
)
def test_invalid_card_is_not_saved(client, body, detail):
    response = client.post("/cards", json=body)

    assert response.status_code == 422
    assert response.json() == {"detail": detail}
    assert count_cards() == 0


def test_category_must_exist(client):
    response = client.post("/cards", json=FULL | {"category_id": 999})

    assert response.status_code == 404
    assert response.json() == {"detail": "카테고리를 찾을 수 없어요."}
    assert count_cards() == 0


def test_token_is_required(client):
    response = TestClient(app).post("/cards", json=FULL)

    assert response.status_code == 401
    assert count_cards() == 0


def create_category(client, name, parent_id=None) -> int:
    body = {"name": name, "parent_id": parent_id}
    return client.post("/categories", json=body).json()["id"]


def create_card(client, title, category_id=None) -> dict:
    body = FULL | {"title": title, "category_id": category_id}
    return client.post("/cards", json=body).json()


def titles(response) -> list[str]:
    return [card["title"] for card in response.json()]


def test_list_is_empty_at_first(client):
    response = client.get("/cards")

    assert response.status_code == 200
    assert response.json() == []


def test_list_cards_newest_first(client):
    first = create_card(client, "첫째")
    second = create_card(client, "둘째")

    response = client.get("/cards")

    assert response.status_code == 200
    assert response.json() == [second, first]


def test_list_orders_by_created_at(client):
    # 나중에 만든(id가 큰) 카드라도 저장 시간이 이르면 뒤에 온다
    with Session(get_engine()) as db:
        for title, year in [("최근", 2026), ("예전", 2025)]:
            db.add(Card(card_type="link", scope="full", title=title, source="기타",
                        created_at=datetime(year, 1, 1)))
            db.commit()

    assert titles(client.get("/cards")) == ["최근", "예전"]


def test_list_includes_subcategories(client):
    parent = create_category(client, "최애")
    child = create_category(client, "무대", parent)
    grandchild = create_category(client, "콘서트", child)
    other = create_category(client, "요리")
    create_card(client, "없음")
    create_card(client, "상위", parent)
    create_card(client, "하위", child)
    create_card(client, "하위의 하위", grandchild)
    create_card(client, "다른", other)

    by_parent = client.get("/cards", params={"category_id": parent})
    by_child = client.get("/cards", params={"category_id": child})

    assert titles(by_parent) == ["하위의 하위", "하위", "상위"]
    assert titles(by_child) == ["하위의 하위", "하위"]
    assert len(client.get("/cards").json()) == 5


@pytest.mark.parametrize(
    "category_id, status_code, detail",
    [
        ("999", 404, "카테고리를 찾을 수 없어요."),
        ("abc", 422, "입력값이 올바르지 않아요."),
    ],
)
def test_list_with_wrong_category(client, category_id, status_code, detail):
    response = client.get("/cards", params={"category_id": category_id})

    assert response.status_code == status_code
    assert response.json() == {"detail": detail}


def test_read_card(client):
    card = create_card(client, "제목")

    response = client.get(f"/cards/{card['id']}")

    assert response.status_code == 200
    assert response.json() == card


def test_missing_card(client):
    response = client.get("/cards/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "카드를 찾을 수 없어요."}


@pytest.mark.parametrize("path", ["/cards", "/cards/1"])
def test_token_is_required_to_read(client, path):
    assert TestClient(app).get(path).status_code == 401


def test_update_card(client):
    category_id = create_category(client, "최애")
    card = create_card(client, "제목")
    changes = {"title": "  새 제목  ", "content": "새 내용", "category_id": category_id}

    response = client.patch(f"/cards/{card['id']}", json=changes)

    assert response.status_code == 200
    assert response.json() == card | changes | {"title": "새 제목"}
    assert client.get(f"/cards/{card['id']}").json() == response.json()


@pytest.mark.parametrize(
    "changes", [{}, {"title": "새 제목"}, {"content": ""}, {"category_id": None}]
)
def test_update_keeps_other_fields(client, changes):
    body = FULL | {
        "title": "제목",
        "content": "내용",
        "category_id": create_category(client, "최애"),
    }
    card = client.post("/cards", json=body).json()

    response = client.patch(f"/cards/{card['id']}", json=changes)

    assert response.status_code == 200
    assert response.json() == card | changes


def test_empty_title_uses_saved_date(client):
    with Session(get_engine()) as db:
        card = Card(card_type="link", scope="full", title="제목", source="X",
                    created_at=datetime(2025, 1, 1, 12))
        db.add(card)
        db.commit()
        card_id = card.id

    response = client.patch(f"/cards/{card_id}", json={"title": "   "})

    assert response.status_code == 200
    assert response.json()["title"] == "X · 2025-01-01"


@pytest.mark.parametrize(
    "changes",
    [
        {"url": YOUTUBE},
        {"scope": "clip"},
        {"start_ms": 0},
        {"title": "새 제목", "source": "YouTube"},
        {"title": None},
        {"content": None},
        {"category_id": "abc"},
    ],
)
def test_invalid_update_changes_nothing(client, changes):
    card = create_card(client, "제목")

    response = client.patch(f"/cards/{card['id']}", json=changes)

    assert response.status_code == 422
    assert response.json() == {"detail": "입력값이 올바르지 않아요."}
    assert client.get(f"/cards/{card['id']}").json() == card


def test_update_to_missing_category(client):
    card = create_card(client, "제목")
    changes = {"title": "새 제목", "category_id": 999}

    response = client.patch(f"/cards/{card['id']}", json=changes)

    assert response.status_code == 404
    assert response.json() == {"detail": "카테고리를 찾을 수 없어요."}
    assert client.get(f"/cards/{card['id']}").json() == card


def test_update_missing_card(client):
    response = client.patch("/cards/999", json={"title": "새 제목"})

    assert response.status_code == 404
    assert response.json() == {"detail": "카드를 찾을 수 없어요."}


def test_token_is_required_to_update(client):
    card = create_card(client, "제목")

    response = TestClient(app).patch(f"/cards/{card['id']}", json={"title": "새 제목"})

    assert response.status_code == 401
    assert client.get(f"/cards/{card['id']}").json() == card


def test_delete_card(client):
    category_id = create_category(client, "최애")
    kept = create_card(client, "남길 카드", category_id)
    card = create_card(client, "지울 카드", category_id)

    response = client.delete(f"/cards/{card['id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/cards/{card['id']}").status_code == 404
    assert client.get("/cards").json() == [kept]
    assert len(client.get("/categories").json()) == 1


def test_delete_missing_card(client):
    card = create_card(client, "제목")
    client.delete(f"/cards/{card['id']}")

    response = client.delete(f"/cards/{card['id']}")

    assert response.status_code == 404
    assert response.json() == {"detail": "카드를 찾을 수 없어요."}


def test_token_is_required_to_delete(client):
    card = create_card(client, "제목")

    response = TestClient(app).delete(f"/cards/{card['id']}")

    assert response.status_code == 401
    assert client.get("/cards").json() == [card]
