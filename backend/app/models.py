from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String)
    # 하위 카테고리가 있으면 상위 카테고리를 삭제할 수 없다(RESTRICT)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), index=True
    )


class Card(Base):
    __tablename__ = "cards"
    __table_args__ = (
        # 시작 시간이 종료 시간보다 앞서야 저장된다
        CheckConstraint("start_ms < end_ms", name="start_before_end"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    card_type: Mapped[str] = mapped_column(String)  # link, image
    scope: Mapped[str | None] = mapped_column(String)  # clip, full (이미지는 없음)
    title: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str | None] = mapped_column(String)  # 이미지 카드는 없음
    source: Mapped[str] = mapped_column(String)
    youtube_video_id: Mapped[str | None] = mapped_column(String)
    start_ms: Mapped[int | None]  # clip일 때만 값이 있다
    end_ms: Mapped[int | None]
    # 카테고리를 삭제하면 카드는 남고 '카테고리 없음'이 된다(SET NULL)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), index=True
    )
    # UTC(세계 표준시)로 저장한다
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
