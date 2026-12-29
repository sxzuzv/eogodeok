import logging
from pathlib import Path
from uuid import uuid4

logger = logging.getLogger(__name__)

IMAGES_FOLDER = "images"
MAX_IMAGE_COUNT = 10
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10MB
# 저장한 확장자별로 응답에 붙일 파일 종류
MEDIA_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "gif": "image/gif",
    "webp": "image/webp",
}


def find_extension(data: bytes) -> str | None:
    """파일 앞부분을 보고 이미지 형식을 확인. 지원하지 않으면 None"""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):  # JPG와 JPEG는 같은 형식
        return "jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def save_image(data_dir: Path, data: bytes, extension: str) -> str:
    """이미지를 저장하고, DB에 적을 상대 경로를 반환"""
    (data_dir / IMAGES_FOLDER).mkdir(parents=True, exist_ok=True)
    # 이름이 겹치지 않게 무작위로 짓는다
    path = f"{IMAGES_FOLDER}/{uuid4().hex}.{extension}"
    (data_dir / path).write_bytes(data)
    return path


def delete_images(data_dir: Path, paths: list[str]) -> None:
    for path in paths:
        try:
            (data_dir / path).unlink(missing_ok=True)
        except OSError:
            # 다른 프로그램이 파일을 쓰고 있는 경우 등. 남은 파일은 기록만 하고 넘어간다
            logger.warning("이미지 파일을 지우지 못했어요: %s", path, exc_info=True)
