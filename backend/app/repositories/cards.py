from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.links import LinkInfo
from app.models import Card, CardImage, Category
from app.schemas import CardCreate, CardUpdate


def create_card(db: Session, data: CardCreate, link: LinkInfo, title: str) -> Card:
    # 화면이 보낸 값에, 서버가 정한 값(제목, 출처, 영상 ID)을 더해 저장
    card = Card(
        **data.model_dump(exclude={"title"}),
        title=title,
        source=link.source,
        youtube_video_id=link.youtube_video_id,
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    return card


def create_image_card(
    db: Session,
    *,
    title: str,
    content: str,
    source: str,
    category_id: int | None,
    paths: list[str],
) -> Card:
    card = Card(
        card_type="image",
        title=title,
        content=content,
        source=source,
        category_id=category_id,
        # 받은 순서가 그대로 position (0번이 썸네일)
        images=[
            CardImage(path=path, position=position)
            for position, path in enumerate(paths)
        ],
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    return card


def get_card(db: Session, card_id: int) -> Card | None:
    return db.get(Card, card_id)


def get_image(db: Session, card_id: int, image_id: int) -> CardImage | None:
    # 다른 카드의 이미지는 꺼내지 않는다
    query = select(CardImage).where(
        CardImage.id == image_id, CardImage.card_id == card_id
    )
    return db.scalar(query)


def list_cards(db: Session, category_id: int | None = None) -> Sequence[Card]:
    # 최신순. 저장 시간은 초 단위라서, 같은 초면 나중에 만든(id가 큰) 카드가 먼저
    query = select(Card).order_by(Card.created_at.desc(), Card.id.desc())

    if category_id is not None:
        # 재귀 CTE: 고른 카테고리에서 시작해 자식, 손자를 계속 찾아 모은다
        tree = (
            select(Category.id)
            .where(Category.id == category_id)
            .cte("category_tree", recursive=True)
        )
        tree = tree.union_all(
            select(Category.id).where(Category.parent_id == tree.c.id)
        )
        query = query.where(Card.category_id.in_(select(tree.c.id)))

    return db.scalars(query).all()


def update_card(db: Session, card: Card, data: CardUpdate) -> Card:
    # exclude_unset: 화면이 실제로 보낸 항목만 꺼낸다
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(card, field, value)
    db.commit()
    db.refresh(card)
    return card


def delete_card(db: Session, card: Card) -> None:
    db.delete(card)
    db.commit()
