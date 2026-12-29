from fastapi import APIRouter, HTTPException, status

from app.api.deps import HttpClientDep
from app.core.links import analyze_link
from app.core.titles import fetch_title
from app.schemas import LinkTitle

router = APIRouter(prefix="/links", tags=["links"])


@router.get("/title", response_model=LinkTitle)
def read_link_title(url: str, client: HttpClientDep):
    url = url.strip()
    link = analyze_link(url)
    if link is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "링크 형식이 올바르지 않아요."
        )
    # 제목을 못 가져와도 오류가 아니다. 화면은 빈칸으로 두면 된다
    return LinkTitle(title=fetch_title(client, url, link))
