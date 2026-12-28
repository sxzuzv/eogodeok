from fastapi import APIRouter, HTTPException, status

from app.api.deps import SessionDep
from app.repositories import categories as repository
from app.schemas import CategoryCreate, CategoryPublic

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryPublic])
def read_categories(db: SessionDep):
    return repository.list_categories(db)


@router.post("", response_model=CategoryPublic, status_code=status.HTTP_201_CREATED)
def create_category(data: CategoryCreate, db: SessionDep):
    if data.parent_id is not None and repository.get_category(db, data.parent_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "상위 카테고리를 찾을 수 없어요")
    return repository.create_category(db, data)
