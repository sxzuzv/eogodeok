from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_engine


def get_db() -> Iterator[Session]:
    # 요청 하나에 세션 하나를 열고, 요청이 끝나면 닫는다
    with Session(get_engine()) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
