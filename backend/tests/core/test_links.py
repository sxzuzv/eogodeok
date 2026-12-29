import pytest

from app.core.links import LinkInfo, analyze_link

VIDEO = "dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.youtube.com/watch?v={VIDEO}",
        f"https://youtube.com/watch?list=abc&v={VIDEO}&t=30s",
        f"https://m.youtube.com/watch?v={VIDEO}",
        f"https://music.youtube.com/watch?v={VIDEO}",
        f"https://youtu.be/{VIDEO}?si=abc&t=30",
        f"https://www.youtube.com/shorts/{VIDEO}",
        f"https://www.youtube.com/live/{VIDEO}",
        f"https://www.youtube.com/embed/{VIDEO}",
    ],
)
def test_youtube_video(url):
    assert analyze_link(url) == LinkInfo("YouTube", VIDEO)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/",
        "https://www.youtube.com/@channel",
        "https://www.youtube.com/watch?v=short",
        "https://youtu.be/",
    ],
)
def test_youtube_without_video(url):
    assert analyze_link(url) == LinkInfo("YouTube")


@pytest.mark.parametrize(
    "url, source",
    [
        ("https://x.com/user/status/1", "X"),
        ("https://mobile.twitter.com/user/status/1", "X"),
        ("https://www.instagram.com/reel/abc/", "Instagram"),
        ("https://example.com/page", "기타"),
        (f"https://notyoutube.com/watch?v={VIDEO}", "기타"),
        (f"https://youtube.com.example.com/watch?v={VIDEO}", "기타"),
    ],
)
def test_other_sources(url, source):
    assert analyze_link(url) == LinkInfo(source)


@pytest.mark.parametrize(
    "url",
    ["", "안녕", "youtube.com/watch", "ftp://example.com", "https://", "http://[abc",
     "https://example.com/a b"],
)
def test_not_a_link(url):
    assert analyze_link(url) is None
