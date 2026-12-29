from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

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


# 앞뒤 공백을 지운 글자 (비어 있어도 됨)
Trimmed = Annotated[str, StringConstraints(strip_whitespace=True)]

# 구간 시간(밀리초). 상한은 PostgreSQL 정수 칸에 담을 수 있는 가장 큰 값
Milliseconds = Annotated[int, Field(ge=0, le=2**31 - 1)]


class CardCreate(BaseModel):
    card_type: Literal["link"]  # 이미지 카드는 POST /cards/image로 만든다
    url: Trimmed
    scope: Literal["clip", "full"]
    start_ms: Milliseconds | None = None
    end_ms: Milliseconds | None = None
    title: Trimmed = ""
    content: str = ""
    category_id: int | None = None


class CardUpdate(BaseModel):
    # 고칠 수 없는 항목(url, scope 등)을 보내면 거절
    model_config = ConfigDict(extra="forbid")

    # 모두 선택 항목. 보내지 않은 항목은 그대로 둔다
    title: Trimmed = ""
    content: str = ""
    category_id: int | None = None  # null이면 '카테고리 없음'


class ImagePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int


class CardPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    card_type: str
    scope: str | None
    title: str
    content: str
    url: str | None
    source: str
    youtube_video_id: str | None
    start_ms: int | None
    end_ms: int | None
    category_id: int | None
    created_at: datetime
    images: list[ImagePublic]  # 링크 카드는 빈 목록

    @field_validator("created_at")
    @classmethod
    def mark_utc(cls, value: datetime) -> datetime:
        # DB의 시간은 UTC인데 표시가 없어서, 응답에 UTC라고 붙여 준다
        return value.replace(tzinfo=UTC)


class LinkTitle(BaseModel):
    title: str | None  # 가져오지 못하면 null
