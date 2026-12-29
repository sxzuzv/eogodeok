from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_engine
from app.core.images import MAX_IMAGE_BYTES
from app.main import app
from app.models import Card
from app.repositories import cards as repository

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
        "images": [],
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


PNG = b"\x89PNG\r\n\x1a\n" + b"png"
JPEG = b"\xff\xd8\xff" + b"jpeg"
GIF = b"GIF89a" + b"gif"
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"webp"


def image_files(*contents) -> list:
    # 파일 이름은 형식 확인에 쓰지 않는다
    return [("images", ("photo.jpeg", content)) for content in contents]


def saved_files(data_dir) -> list:
    return list(data_dir.glob("images/*"))


def test_create_image_card(client, temp_data_dir):
    category_id = create_category(client, "최애")
    data = {
        "title": "  전시  ",
        "content": "후기",
        "source": "  성수동 전시  ",
        "category_id": str(category_id),
    }

    response = client.post(
        "/cards/image", data=data, files=image_files(PNG, JPEG, GIF, WEBP)
    )

    assert response.status_code == 201
    card = response.json()
    assert card["card_type"] == "image"
    assert card["title"] == "전시"
    assert card["content"] == "후기"
    assert card["source"] == "성수동 전시"
    assert card["category_id"] == category_id
    for field in ["url", "scope", "start_ms", "end_ms", "youtube_video_id"]:
        assert card[field] is None
    assert [image["position"] for image in card["images"]] == [0, 1, 2, 3]
    assert client.get(f"/cards/{card['id']}").json() == card

    # DB에는 상대 경로만 저장하고, 보낸 순서와 내용이 그대로여야 한다
    with Session(get_engine()) as db:
        paths = [image.path for image in db.get(Card, card["id"]).images]
    assert all(path.startswith("images/") for path in paths)
    assert [path.rsplit(".", 1)[1] for path in paths] == ["png", "jpg", "gif", "webp"]
    assert [(temp_data_dir / path).read_bytes() for path in paths] == [
        PNG, JPEG, GIF, WEBP
    ]


@pytest.mark.parametrize(
    "data, source, title_source",
    [
        ({}, "이미지", "이미지"),
        ({"source": "  ", "title": "  ", "category_id": ""}, "이미지", "이미지"),
        ({"source": "성수동"}, "성수동", "성수동"),
    ],
)
def test_image_card_defaults(client, data, source, title_source):
    response = client.post("/cards/image", data=data, files=image_files(PNG))

    assert response.status_code == 201
    card = response.json()
    assert card["source"] == source
    assert card["title"] == f"{title_source} · {date.today().isoformat()}"
    assert card["content"] == ""
    assert card["category_id"] is None


def test_image_limits_are_inclusive(client):
    largest = PNG + b"0" * (MAX_IMAGE_BYTES - len(PNG))

    response = client.post(
        "/cards/image", files=image_files(largest, *[PNG] * 9)
    )

    assert response.status_code == 201
    assert len(response.json()["images"]) == 10


@pytest.mark.parametrize(
    "contents, status_code, detail",
    [
        ([], 422, "이미지를 1장 이상 첨부해 주세요."),
        ([PNG] * 11, 422, "이미지는 최대 10장까지 첨부할 수 있어요."),
        (
            [PNG, PNG + b"0" * MAX_IMAGE_BYTES],
            413,
            "이미지 한 장은 10MB를 넘을 수 없어요.",
        ),
        ([PNG, b"<svg></svg>"], 422, "PNG, JPG(JPEG), GIF, WEBP 이미지만 첨부할 수 있어요."),
        ([b""], 422, "PNG, JPG(JPEG), GIF, WEBP 이미지만 첨부할 수 있어요."),
    ],
    ids=["none", "too-many", "too-big", "not-image", "empty"],
)
def test_invalid_image_card_saves_nothing(
    client, temp_data_dir, contents, status_code, detail
):
    response = client.post(
        "/cards/image", data={"title": "제목"}, files=image_files(*contents)
    )

    assert response.status_code == status_code
    assert response.json() == {"detail": detail}
    assert count_cards() == 0
    assert saved_files(temp_data_dir) == []


def test_image_card_category_must_exist(client, temp_data_dir):
    response = client.post(
        "/cards/image", data={"category_id": "999"}, files=image_files(PNG)
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "카테고리를 찾을 수 없어요."}
    assert count_cards() == 0
    assert saved_files(temp_data_dir) == []


def test_files_are_removed_when_saving_fails(client, temp_data_dir, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("DB 저장 실패")

    monkeypatch.setattr(repository, "create_image_card", fail)

    with pytest.raises(RuntimeError):
        client.post("/cards/image", files=image_files(PNG, JPEG))

    assert saved_files(temp_data_dir) == []


def test_token_is_required_for_image_card(client, temp_data_dir):
    response = TestClient(app).post("/cards/image", files=image_files(PNG))

    assert response.status_code == 401
    assert saved_files(temp_data_dir) == []


def create_image_card(client, *contents) -> dict:
    return client.post("/cards/image", files=image_files(*contents)).json()


def image_url(card, index=0) -> str:
    return f"/cards/{card['id']}/images/{card['images'][index]['id']}"


@pytest.mark.parametrize(
    "content, media_type",
    [(PNG, "image/png"), (JPEG, "image/jpeg"), (GIF, "image/gif"),
     (WEBP, "image/webp")],
    ids=["png", "jpeg", "gif", "webp"],
)
def test_read_card_image(client, content, media_type):
    card = create_image_card(client, content)

    response = client.get(image_url(card))

    assert response.status_code == 200
    assert response.content == content
    assert response.headers["content-type"] == media_type


def test_cannot_read_image_through_other_card(client):
    card = create_image_card(client, PNG)
    other = create_image_card(client, JPEG)
    image_id = card["images"][0]["id"]

    for url in [
        f"/cards/{other['id']}/images/{image_id}",
        f"/cards/999/images/{image_id}",
        f"/cards/{card['id']}/images/999",
    ]:
        response = client.get(url)

        assert response.status_code == 404
        assert response.json() == {"detail": "이미지를 찾을 수 없어요."}


def test_missing_image_file(client, temp_data_dir):
    card = create_image_card(client, PNG)
    for path in saved_files(temp_data_dir):
        path.unlink()

    response = client.get(image_url(card))

    assert response.status_code == 404
    assert response.json() == {"detail": "이미지를 찾을 수 없어요."}


def test_token_is_required_to_read_image(client):
    card = create_image_card(client, PNG)

    assert TestClient(app).get(image_url(card)).status_code == 401


def test_delete_image_card_removes_only_its_files(client, temp_data_dir):
    kept = create_image_card(client, GIF)
    kept_files = saved_files(temp_data_dir)
    card = create_image_card(client, PNG, JPEG)

    response = client.delete(f"/cards/{card['id']}")

    assert response.status_code == 204
    assert saved_files(temp_data_dir) == kept_files
    assert client.get(image_url(kept)).content == GIF


def test_delete_image_card_with_missing_file(client, temp_data_dir):
    card = create_image_card(client, PNG)
    for path in saved_files(temp_data_dir):
        path.unlink()

    assert client.delete(f"/cards/{card['id']}").status_code == 204
    assert count_cards() == 0


def test_card_is_deleted_even_if_file_cannot_be_removed(client, monkeypatch):
    card = create_image_card(client, PNG)

    def fail(*args, **kwargs):
        raise PermissionError("사용 중인 파일")

    monkeypatch.setattr(Path, "unlink", fail)

    assert client.delete(f"/cards/{card['id']}").status_code == 204
    assert count_cards() == 0


def test_files_stay_when_delete_fails(client, temp_data_dir, monkeypatch):
    card = create_image_card(client, PNG)

    def fail(*args, **kwargs):
        raise RuntimeError("DB 삭제 실패")

    monkeypatch.setattr(repository, "delete_card", fail)

    with pytest.raises(RuntimeError):
        client.delete(f"/cards/{card['id']}")

    assert len(saved_files(temp_data_dir)) == 1
