import secrets
from collections.abc import Iterator
from typing import Annotated

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_engine


def get_db() -> Iterator[Session]:
    # 요청 하나에 세션 하나를 열고, 요청이 끝나면 닫는다
    with Session(get_engine()) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]


def get_http_client() -> Iterator[httpx.Client]:
    # 바깥 사이트에 요청하는 도구. 5초 안에 답이 없으면 포기한다
    with httpx.Client(timeout=5) as client:
        yield client


HttpClientDep = Annotated[httpx.Client, Depends(get_http_client)]


# 요청의 "Authorization: Bearer <토큰>" 헤더를 읽음
bearer = HTTPBearer(auto_error=False)


def verify_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    token = get_settings().token.get_secret_value()
    # 서버에 토큰이 설정되지 않았으면 모든 요청 차단
    if (
        not token
        or credentials is None
        or not secrets.compare_digest(credentials.credentials.encode(), token.encode())
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="인증에 실패했어요.",
            headers={"WWW-Authenticate": "Bearer"},
        )
