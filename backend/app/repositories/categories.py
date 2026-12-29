from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category
from app.schemas import CategoryCreate, CategoryUpdate


def get_category(db: Session, category_id: int) -> Category | None:
    return db.get(Category, category_id)


def list_categories(db: Session) -> Sequence[Category]:
    # 만든 순서대로 반환
    return db.scalars(select(Category).order_by(Category.id)).all()


def create_category(db: Session, data: CategoryCreate) -> Category:
    category = Category(**data.model_dump())
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


def has_children(db: Session, category_id: int) -> bool:
    query = select(Category.id).where(Category.parent_id == category_id).limit(1)
    return db.scalar(query) is not None


def update_category(db: Session, category: Category, data: CategoryUpdate) -> Category:
    category.name = data.name
    db.commit()
    db.refresh(category)
    return category


def delete_category(db: Session, category: Category) -> None:
    # 안에 있던 카드는 DB가 '카테고리 없음'으로 변경 (SET NULL)
    db.delete(category)
    db.commit()
