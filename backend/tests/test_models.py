import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import Base, get_engine
from app.models import Card, CardImage, Category


@pytest.fixture
def db():
    # 마이그레이션은 다음 작업이라, 테스트에서는 모델로 바로 테이블을 만든다
    Base.metadata.create_all(get_engine())
    with Session(get_engine()) as session:
        yield session


def make_card(**values) -> Card:
    card = {"card_type": "link", "scope": "full", "title": "제목", "source": "기타"}
    return Card(**(card | values))


def test_card_without_category(db):
    card = make_card()
    db.add(card)
    db.commit()

    assert card.category_id is None
    assert card.content == ""
    assert card.created_at is not None


def test_deleting_category_keeps_cards(db):
    category = Category(name="최애")
    db.add(category)
    db.flush()
    card = make_card(category_id=category.id)
    db.add(card)
    db.commit()

    db.delete(category)
    db.commit()
    db.refresh(card)

    assert card.category_id is None


def test_cannot_delete_category_with_child(db):
    parent = Category(name="상위")
    db.add(parent)
    db.flush()
    db.add(Category(name="하위", parent_id=parent.id))
    db.commit()

    db.delete(parent)
    with pytest.raises(IntegrityError):
        db.commit()


def test_card_cannot_use_missing_category(db):
    db.add(make_card(category_id=999))

    with pytest.raises(IntegrityError):
        db.commit()


@pytest.mark.parametrize("start_ms, end_ms", [(1000, 1000), (2000, 1000)])
def test_clip_start_must_be_before_end(db, start_ms, end_ms):
    db.add(make_card(scope="clip", start_ms=start_ms, end_ms=end_ms))

    with pytest.raises(IntegrityError):
        db.commit()


def test_card_images_are_ordered_by_position(db):
    card = make_card(
        images=[
            CardImage(path="images/b.png", position=1),
            CardImage(path="images/a.png", position=0),
        ]
    )
    db.add(card)
    db.commit()
    db.refresh(card)

    assert [image.path for image in card.images] == ["images/a.png", "images/b.png"]


def test_deleting_card_deletes_image_records(db):
    card = make_card(images=[CardImage(path="images/a.png", position=0)])
    db.add(card)
    db.commit()

    db.delete(card)
    db.commit()

    assert db.scalars(select(CardImage)).all() == []


def test_image_cannot_use_missing_card(db):
    db.add(CardImage(card_id=999, path="images/a.png", position=0))

    with pytest.raises(IntegrityError):
        db.commit()
