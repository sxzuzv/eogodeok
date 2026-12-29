import secrets
from collections.abc import Iterator
from typing import Annotated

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
