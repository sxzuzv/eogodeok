import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

import httpx

from app.core.links import LinkInfo

YOUTUBE_OEMBED = "https://www.youtube.com/oembed"
X_OEMBED = "https://publish.x.com/oembed"
# 게시글 주소의 경로: /<계정>/status/<게시글 번호>
X_POST_PATH = re.compile(r"/([A-Za-z0-9_]+)/status/([0-9]+)(?:/.*)?")
# 게시글 끝에 붙는 사진·링크 주소
TRAILING_LINKS = re.compile(r"(\s*(https://t\.co/|pic\.(twitter|x)\.com/)\S+)+$")
# 페이지는 앞부분만 읽는다. 제목은 앞쪽에 있고, 큰 파일을 통째로 받지 않기 위해서
MAX_PAGE_BYTES = 1024 * 1024  # 1MB
# <meta charset="euc-kr"> 처럼 페이지 안에 적힌 글자 방식
META_CHARSET = re.compile(rb"""<meta[^>]+charset=["']?([A-Za-z0-9_-]+)""", re.I)


class TitleParser(HTMLParser):
    """HTML에서 첫 번째 <title> 안의 글자를 모은다"""

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.inside = False
        self.done = False

    def handle_starttag(self, tag, attrs):
        if tag == "title" and not self.done:
            self.inside = True

    def handle_endtag(self, tag):
        if tag == "title" and self.inside:
            self.inside = False
            self.done = True

    def handle_data(self, data):
        if self.inside:
            self.parts.append(data)


class PostParser(HTMLParser):
    """X가 보내 준 HTML에서 첫 번째 <p>(게시글 내용)의 글자를 모은다"""

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.inside = False
        self.done = False

    def handle_starttag(self, tag, attrs):
        if tag == "p" and not self.done:
            self.inside = True
        elif tag == "br" and self.inside:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag == "p" and self.inside:
            self.inside = False
            self.done = True

    def handle_data(self, data):
        if self.inside:
            self.parts.append(data)


def fetch_title(client: httpx.Client, url: str, link: LinkInfo) -> str | None:
    """링크의 콘텐츠 제목을 가져온다. 가져올 수 없으면 None"""
    try:
        if link.youtube_video_id is not None:
            return fetch_youtube_title(client, link.youtube_video_id)
        if link.source == "X":
            return fetch_x_title(client, url)
        if link.source == "기타":
            return fetch_page_title(client, url)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError):
        # 연결 실패, 시간 초과, 오류 응답, 잘못된 주소나 응답
        return None
    # Instagram, 영상이 아닌 유튜브 페이지
    return None


def fetch_youtube_title(client: httpx.Client, video_id: str) -> str | None:
    # 받은 링크를 그대로 보내지 않고, 영상 ID로 주소를 새로 만든다
    video_url = f"https://www.youtube.com/watch?v={video_id}"
    response = client.get(YOUTUBE_OEMBED, params={"url": video_url, "format": "json"})
    response.raise_for_status()
    data = response.json()

    title = data.get("title") if isinstance(data, dict) else None
    if not isinstance(title, str):
        return None
    return title.strip() or None


def fetch_x_title(client: httpx.Client, url: str) -> str | None:
    post = X_POST_PATH.fullmatch(urlsplit(url).path)
    if post is None:  # 프로필처럼 게시글이 아닌 주소
        return None
    account, post_id = post.groups()
    response = client.get(
        X_OEMBED,
        params={
            "url": f"https://twitter.com/{account}/status/{post_id}",
            "omit_script": "true",
        },
    )
    response.raise_for_status()
    data = response.json()

    html = data.get("html") if isinstance(data, dict) else None
    if not isinstance(html, str):
        return None
    parser = PostParser()
    parser.feed(html)
    text = " ".join("".join(parser.parts).split())
    return TRAILING_LINKS.sub("", text) or None


def fetch_page_title(client: httpx.Client, url: str) -> str | None:
    # stream: 내용을 조금씩 받아서, 필요한 만큼만 읽고 멈춘다
    with client.stream("GET", url, follow_redirects=True) as response:
        response.raise_for_status()
        if "text/html" not in response.headers.get("content-type", ""):
            return None
        page = bytearray()
        for chunk in response.iter_bytes():
            page += chunk
            if len(page) >= MAX_PAGE_BYTES:
                break
        charset = response.charset_encoding

    parser = TitleParser()
    parser.feed(decode_page(bytes(page[:MAX_PAGE_BYTES]), charset))
    # 줄바꿈과 연속된 공백은 한 칸으로
    return " ".join("".join(parser.parts).split()) or None


def decode_page(page: bytes, charset: str | None) -> str:
    """받은 바이트를 글자로 바꾼다"""
    if charset is None:
        found = META_CHARSET.search(page)
        charset = found.group(1).decode() if found else "utf-8"
    try:
        return page.decode(charset, errors="replace")
    except LookupError:  # 모르는 글자 방식
        return page.decode("utf-8", errors="replace")
