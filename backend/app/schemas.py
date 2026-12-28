from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

# 앞뒤 공백을 지우고, 한 글자 이상이어야 함
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class CategoryCreate(BaseModel):
    name: Name
    parent_id: int | None = None  # 없으면 최상위 카테고리


class CategoryUpdate(BaseModel):
    name: Name  # 이름만 변경 가능


class CategoryPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    parent_id: int | None
