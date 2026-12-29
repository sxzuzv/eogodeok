import httpx

from app.core.links import LinkInfo

YOUTUBE_OEMBED = "https://www.youtube.com/oembed"


def fetch_title(client: httpx.Client, link: LinkInfo) -> str | None:
    """링크의 콘텐츠 제목을 가져온다. 가져올 수 없으면 None"""
    # 지금은 유튜브 영상만 지원
    if link.youtube_video_id is None:
        return None
    # 받은 링크를 그대로 보내지 않고, 영상 ID로 주소를 새로 만든다
    video_url = f"https://www.youtube.com/watch?v={link.youtube_video_id}"
    try:
        response = client.get(
            YOUTUBE_OEMBED, params={"url": video_url, "format": "json"}
        )
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError):
        # 연결 실패, 시간 초과, 오류 응답, JSON이 아닌 응답
        return None

    title = data.get("title") if isinstance(data, dict) else None
    if not isinstance(title, str):
        return None
    return title.strip() or None
