from sqlalchemy.orm import Session

from app.core.links import LinkInfo
from app.models import Card
from app.schemas import CardCreate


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
