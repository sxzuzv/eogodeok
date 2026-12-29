from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext

from app.core.config import BACKEND_DIR
from app.core.db import Base, get_engine


def test_migrations_match_models(monkeypatch):
    monkeypatch.chdir(BACKEND_DIR)

    command.upgrade(Config("alembic.ini"), "head")

    # 마이그레이션으로 만든 테이블과 모델 사이에 다른 점이 없어야 한다
    with get_engine().connect() as connection:
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []
