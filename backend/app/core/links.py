import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

YOUTUBE_HOSTS = {"youtube.com", "youtube-nocookie.com", "youtu.be"}
X_HOSTS = {"x.com", "twitter.com"}
INSTAGRAM_HOSTS = {"instagram.com"}

# 유튜브 영상 ID는 영문, 숫자, -, _ 로 된 11글자
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")


@dataclass
class LinkInfo:
    source: str  # YouTube, X, Instagram, 기타
    youtube_video_id: str | None = None


def analyze_link(url: str) -> LinkInfo | None:
    """링크의 출처와 유튜브 영상 ID를 확인. 링크 형식이 아니면 None"""
    if any(char.isspace() for char in url):
        return None
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not host:
        return None

    # www.youtube.com, m.youtube.com 등은 같은 사이트로 취급
    for prefix in ("www.", "m.", "mobile.", "music."):
        host = host.removeprefix(prefix)

    if host in YOUTUBE_HOSTS:
        return LinkInfo("YouTube", find_video_id(host, parts.path, parts.query))
    if host in X_HOSTS:
        return LinkInfo("X")
    if host in INSTAGRAM_HOSTS:
        return LinkInfo("Instagram")
    return LinkInfo("기타")


def find_video_id(host: str, path: str, query: str) -> str | None:
    segments = [segment for segment in path.split("/") if segment]
    video_id = ""

    if host == "youtu.be":  # youtu.be/<ID>
        video_id = segments[0] if segments else ""
    elif segments == ["watch"]:  # youtube.com/watch?v=<ID>
        video_id = parse_qs(query).get("v", [""])[0]
    elif len(segments) == 2 and segments[0] in ("shorts", "embed", "live"):
        video_id = segments[1]

    return video_id if VIDEO_ID.fullmatch(video_id) else None
