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
