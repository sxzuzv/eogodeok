from fastapi import APIRouter, HTTPException, status

from app.api.deps import SessionDep
from app.models import Category
from app.repositories import categories as repository
from app.schemas import CategoryCreate, CategoryPublic, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["categories"])


def get_category_or_404(db: SessionDep, category_id: int) -> Category:
    category = repository.get_category(db, category_id)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "카테고리를 찾을 수 없어요.")
    return category


@router.get("", response_model=list[CategoryPublic])
def read_categories(db: SessionDep):
    return repository.list_categories(db)


@router.post("", response_model=CategoryPublic, status_code=status.HTTP_201_CREATED)
def create_category(data: CategoryCreate, db: SessionDep):
    if data.parent_id is not None and repository.get_category(db, data.parent_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "상위 카테고리를 찾을 수 없어요.")
    return repository.create_category(db, data)


@router.patch("/{category_id}", response_model=CategoryPublic)
def update_category(category_id: int, data: CategoryUpdate, db: SessionDep):
    category = get_category_or_404(db, category_id)
    return repository.update_category(db, category, data)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, db: SessionDep):
    category = get_category_or_404(db, category_id)
    if repository.has_children(db, category_id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "하위 카테고리가 있어서 삭제할 수 없어요."
        )
    repository.delete_category(db, category)
