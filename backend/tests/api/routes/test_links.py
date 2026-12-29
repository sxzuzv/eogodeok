import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_http_client
from app.core.titles import MAX_PAGE_BYTES
from app.main import app

VIDEO = "dQw4w9WgXcQ"
YOUTUBE = f"https://youtu.be/{VIDEO}?t=30"


@pytest.fixture
def fake_site():
    # 실제 사이트 대신 가짜 응답을 돌려준다. reply를 바꿔서 상황을 만든다
    class FakeSite:
        requests: list[httpx.Request] = []

        def reply(self, request):
            return httpx.Response(200, json={"title": "  영상 제목  "})

    site = FakeSite()
    site.requests = []

    def handle(request):
        site.requests.append(request)
        return site.reply(request)

    def get_fake_client():
        with httpx.Client(transport=httpx.MockTransport(handle)) as client:
            yield client

    app.dependency_overrides[get_http_client] = get_fake_client
    yield site
    app.dependency_overrides.clear()


def read_title(client, url):
    return client.get("/links/title", params={"url": url})


def test_youtube_title(client, fake_site):
    response = read_title(client, f"  {YOUTUBE}  ")

    assert response.status_code == 200
    assert response.json() == {"title": "영상 제목"}
    [request] = fake_site.requests
    assert request.url.host == "www.youtube.com"
    assert request.url.path == "/oembed"
    assert request.url.params["url"] == f"https://www.youtube.com/watch?v={VIDEO}"


def timeout(request):
    raise httpx.ConnectTimeout("시간 초과", request=request)


@pytest.mark.parametrize(
    "reply",
    [
        timeout,
        lambda request: httpx.Response(404, text="Not Found"),
        lambda request: httpx.Response(401, text="Unauthorized"),
        lambda request: httpx.Response(200, text="<html></html>"),
        lambda request: httpx.Response(200, json=[]),
        lambda request: httpx.Response(200, json={}),
        lambda request: httpx.Response(200, json={"title": "   "}),
    ],
    ids=["timeout", "404", "401", "not-json", "not-object", "no-title", "blank"],
)
def test_title_is_null_when_fetch_fails(client, fake_site, reply):
    fake_site.reply = reply

    response = read_title(client, YOUTUBE)

    assert response.status_code == 200
    assert response.json() == {"title": None}


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/@channel",
        "https://x.com/user",
        "https://www.instagram.com/reel/abc/",
    ],
)
def test_unsupported_link_is_not_requested(client, fake_site, url):
    response = read_title(client, url)

    assert response.json() == {"title": None}
    assert fake_site.requests == []


@pytest.mark.parametrize(
    "params, detail",
    [
        ({"url": "안녕"}, "링크 형식이 올바르지 않아요."),
        ({"url": ""}, "링크 형식이 올바르지 않아요."),
        ({}, "입력값이 올바르지 않아요."),
    ],
)
def test_not_a_link(client, fake_site, params, detail):
    response = client.get("/links/title", params=params)

    assert response.status_code == 422
    assert response.json() == {"detail": detail}
    assert fake_site.requests == []


def test_token_is_required(client, fake_site):
    response = read_title(TestClient(app), YOUTUBE)

    assert response.status_code == 401
    assert fake_site.requests == []


PAGE = "https://example.com/post"


def html(body: bytes, content_type="text/html; charset=utf-8", status_code=200):
    return lambda request: httpx.Response(
        status_code, content=body, headers={"content-type": content_type}
    )


@pytest.mark.parametrize(
    "reply, title",
    [
        (html("<head><title>\n 글 &amp;  제목\n</title></head>".encode()), "글 & 제목"),
        (html(b"<title>first</title><svg><title>icon</title></svg>"), "first"),
        (
            html("<title>한글 제목</title>".encode("euc-kr"), "text/html; charset=euc-kr"),
            "한글 제목",
        ),
        (
            html('<meta charset="euc-kr"><title>한글</title>'.encode("euc-kr"), "text/html"),
            "한글",
        ),
        (html(b"<title>ok</title>", "text/html; charset=unknown"), "ok"),
    ],
    ids=["spaces-entities", "first-only", "header-charset", "meta-charset", "unknown"],
)
def test_page_title(client, fake_site, reply, title):
    fake_site.reply = reply

    response = read_title(client, PAGE)

    assert response.json() == {"title": title}
    assert [str(request.url) for request in fake_site.requests] == [PAGE]


@pytest.mark.parametrize(
    "reply",
    [
        timeout,
        html(b"<title>Not Found</title>", status_code=404),
        html(b"<title>file</title>", "application/octet-stream"),
        html(b"<p>no title</p>"),
        html(b"<title>  </title>"),
        html(b" " * MAX_PAGE_BYTES + b"<title>too late</title>"),
    ],
    ids=["timeout", "404", "not-html", "no-title", "blank", "too-far"],
)
def test_page_title_is_null(client, fake_site, reply):
    fake_site.reply = reply

    response = read_title(client, PAGE)

    assert response.status_code == 200
    assert response.json() == {"title": None}


def test_page_title_follows_redirect(client, fake_site):
    def reply(request):
        if request.url.path == "/post":
            return httpx.Response(301, headers={"location": "/moved"})
        return html(b"<title>moved</title>")(request)

    fake_site.reply = reply

    assert read_title(client, PAGE).json() == {"title": "moved"}


def test_page_with_wrong_port(client, fake_site):
    response = read_title(client, "https://example.com:abc/")

    assert response.status_code == 200
    assert response.json() == {"title": None}


POST = "https://x.com/user_1/status/123?s=20"


def embed(text: str):
    html = (
        f'<blockquote class="twitter-tweet"><p lang="ko" dir="ltr">{text}</p>'
        '&mdash; 이름 (@user_1) <a href="https://twitter.com/">날짜</a></blockquote>'
    )
    return lambda request: httpx.Response(200, json={"html": html})


@pytest.mark.parametrize(
    "text, title",
    [
        ("오늘 &amp; 내일<br>무대", "오늘 & 내일 무대"),
        ('사진 <a href="#">#최애</a> <a href="#">pic.twitter.com/abc</a>', "사진 #최애"),
        (
            '링크 <a href="#">https://t.co/a</a> 설명 <a href="#">https://t.co/b</a>',
            "링크 https://t.co/a 설명",
        ),
        ('<a href="#">pic.x.com/abc</a>', None),
    ],
    ids=["line-break", "photo", "middle-link", "photo-only"],
)
def test_x_post_title(client, fake_site, text, title):
    fake_site.reply = embed(text)

    response = read_title(client, POST)

    assert response.json() == {"title": title}
    [request] = fake_site.requests
    assert request.url.host == "publish.x.com"
    assert request.url.params["url"] == "https://twitter.com/user_1/status/123"


@pytest.mark.parametrize(
    "reply",
    [
        timeout,
        lambda request: httpx.Response(404, text="Not Found"),
        lambda request: httpx.Response(403, text="Forbidden"),
        lambda request: httpx.Response(200, json={}),
    ],
    ids=["timeout", "404", "403", "no-html"],
)
def test_x_title_is_null(client, fake_site, reply):
    fake_site.reply = reply

    response = read_title(client, POST)

    assert response.status_code == 200
    assert response.json() == {"title": None}
