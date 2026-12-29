from datetime import date

from fastapi import APIRouter, HTTPException, status

from app.api.deps import SessionDep
from app.core.links import LinkInfo, analyze_link
from app.models import Card
from app.repositories import cards as repository
from app.repositories import categories as category_repository
from app.schemas import CardCreate, CardPublic

router = APIRouter(prefix="/cards", tags=["cards"])


def invalid(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail)


def check_category(db: SessionDep, category_id: int | None) -> None:
    """카테고리를 골랐다면 실제로 있는지 확인"""
    if category_id is None:
        return
    if category_repository.get_category(db, category_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "카테고리를 찾을 수 없어요.")


def get_card_or_404(db: SessionDep, card_id: int) -> Card:
    card = repository.get_card(db, card_id)
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "카드를 찾을 수 없어요.")
    return card


def check_scope(data: CardCreate, link: LinkInfo) -> None:
    """저장 범위(구간/전체)에 맞는 값인지 확인"""
    if data.scope == "full":
        if data.start_ms is not None or data.end_ms is not None:
            raise invalid("전체 저장에는 구간 시간을 넣을 수 없어요.")
        return

    if link.youtube_video_id is None:
        raise invalid("유튜브 영상 링크만 구간으로 저장할 수 있어요.")
    if data.start_ms is None or data.end_ms is None:
        raise invalid("구간의 시작과 끝 시간을 입력해 주세요.")
    if data.start_ms >= data.end_ms:
        raise invalid("시작 시간은 끝 시간보다 앞서야 해요.")


@router.get("", response_model=list[CardPublic])
def read_cards(db: SessionDep, category_id: int | None = None):
    check_category(db, category_id)
    return repository.list_cards(db, category_id)


@router.get("/{card_id}", response_model=CardPublic)
def read_card(card_id: int, db: SessionDep):
    return get_card_or_404(db, card_id)


@router.post("", response_model=CardPublic, status_code=status.HTTP_201_CREATED)
def create_card(data: CardCreate, db: SessionDep):
    link = analyze_link(data.url)
    if link is None:
        raise invalid("링크 형식이 올바르지 않아요.")
    check_scope(data, link)
    check_category(db, data.category_id)

    # 제목이 비어 있으면 '출처 · 저장 날짜'
    title = data.title or f"{link.source} · {date.today().isoformat()}"
    return repository.create_card(db, data, link, title)
