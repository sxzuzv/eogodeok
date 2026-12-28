from functools import lru_cache

from sqlalchemy import Engine, MetaData, create_engine, event, make_url
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    # 모든 테이블 모델이 이 클래스를 물려받는다
    # 제약 조건에 정해진 이름을 붙여야 나중에 마이그레이션에서 고칠 수 있다
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def enable_sqlite_foreign_keys(engine: Engine) -> None:
    # SQLite는 외래 키 검사가 꺼져 있어서, 연결할 때마다 켠다
    @event.listens_for(engine, "connect")
    def set_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)

    url = make_url(settings.database_url)
    if url.get_backend_name() != "sqlite":
        return create_engine(url)

    # FastAPI는 요청을 여러 스레드에서 처리하므로 SQLite의 스레드 검사를 끈다
    engine = create_engine(url, connect_args={"check_same_thread": False})
    enable_sqlite_foreign_keys(engine)
    return engine
