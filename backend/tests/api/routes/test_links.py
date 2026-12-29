import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_http_client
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
        "https://x.com/user/status/1",
        "https://www.instagram.com/reel/abc/",
        "https://example.com/page",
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
