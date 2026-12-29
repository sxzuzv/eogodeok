from datetime import UTC, date
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import SessionDep
from app.core.config import get_settings
from app.core.images import (
    MAX_IMAGE_BYTES,
    MAX_IMAGE_COUNT,
    MEDIA_TYPES,
    delete_images,
    find_extension,
    save_image,
)
from app.core.links import LinkInfo, analyze_link
from app.models import Card
from app.repositories import cards as repository
from app.repositories import categories as category_repository
from app.schemas import CardCreate, CardPublic, CardUpdate, Trimmed

router = APIRouter(prefix="/cards", tags=["cards"])


def invalid(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail)


def default_title(source: str, saved_on: date) -> str:
    """제목이 비어 있을 때 쓰는 '출처 · 저장 날짜'"""
    return f"{source} · {saved_on.isoformat()}"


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


def read_images(files: list[UploadFile]) -> list[tuple[bytes, str]]:
    """첨부 파일을 모두 확인한 뒤 (내용, 확장자) 목록으로 반환"""
    if not files:
        raise invalid("이미지를 1장 이상 첨부해 주세요.")
    if len(files) > MAX_IMAGE_COUNT:
        raise invalid("이미지는 최대 10장까지 첨부할 수 있어요.")

    images = []
    for file in files:
        # 제한보다 1바이트만 더 읽으면 넘었는지 알 수 있다
        data = file.file.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE,
                "이미지 한 장은 10MB를 넘을 수 없어요.",
            )
        extension = find_extension(data)
        if extension is None:
            raise invalid("PNG, JPG(JPEG), GIF, WEBP 이미지만 첨부할 수 있어요.")
        images.append((data, extension))
    return images


@router.get("", response_model=list[CardPublic])
def read_cards(db: SessionDep, category_id: int | None = None):
    check_category(db, category_id)
    return repository.list_cards(db, category_id)


@router.get("/{card_id}", response_model=CardPublic)
def read_card(card_id: int, db: SessionDep):
    return get_card_or_404(db, card_id)


@router.get("/{card_id}/images/{image_id}", response_class=FileResponse)
def read_card_image(card_id: int, image_id: int, db: SessionDep):
    image = repository.get_image(db, card_id, image_id)
    path = None if image is None else get_settings().data_dir / image.path
    # 기록이 없거나 파일이 사라졌으면 404
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "이미지를 찾을 수 없어요.")
    return FileResponse(path, media_type=MEDIA_TYPES[path.suffix.removeprefix(".")])


@router.post("", response_model=CardPublic, status_code=status.HTTP_201_CREATED)
def create_card(data: CardCreate, db: SessionDep):
    link = analyze_link(data.url)
    if link is None:
        raise invalid("링크 형식이 올바르지 않아요.")
    check_scope(data, link)
    check_category(db, data.category_id)

    title = data.title or default_title(link.source, date.today())
    return repository.create_card(db, data, link, title)


@router.post("/image", response_model=CardPublic, status_code=status.HTTP_201_CREATED)
def create_image_card(
    db: SessionDep,
    images: Annotated[list[UploadFile] | None, File()] = None,
    title: Annotated[Trimmed, Form()] = "",
    content: Annotated[str, Form()] = "",
    source: Annotated[Trimmed, Form()] = "",
    category_id: Annotated[int | None, Form()] = None,
):
    files = read_images(images or [])
    check_category(db, category_id)
    source = source or "이미지"
    title = title or default_title(source, date.today())

    data_dir = get_settings().data_dir
    paths: list[str] = []
    try:
        for data, extension in files:
            paths.append(save_image(data_dir, data, extension))
        return repository.create_image_card(
            db,
            title=title,
            content=content,
            source=source,
            category_id=category_id,
            paths=paths,
        )
    except Exception:
        # 저장에 실패하면 먼저 만든 파일을 지운다
        delete_images(data_dir, paths)
        raise


@router.patch("/{card_id}", response_model=CardPublic)
def update_card(card_id: int, data: CardUpdate, db: SessionDep):
    card = get_card_or_404(db, card_id)
    check_category(db, data.category_id)

    # 제목을 비우면 카드를 담은 날짜로 채움 (DB의 UTC 시간을 PC 시간으로 바꿔서)
    if "title" in data.model_fields_set and not data.title:
        saved_on = card.created_at.replace(tzinfo=UTC).astimezone().date()
        data.title = default_title(card.source, saved_on)
    return repository.update_card(db, card, data)


@router.delete("/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_card(card_id: int, db: SessionDep):
    card = get_card_or_404(db, card_id)
    # 삭제하면 기록을 읽을 수 없으니 파일 경로를 먼저 챙긴다
    paths = [image.path for image in card.images]
    repository.delete_card(db, card)
    # DB에서 지운 뒤에 파일을 지운다 (DB 삭제가 실패하면 파일은 남는다)
    delete_images(get_settings().data_dir, paths)
