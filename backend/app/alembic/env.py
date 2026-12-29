from logging.config import fileConfig

from alembic import context

from app import models  # noqa: F401  (모델을 불러와야 Base.metadata에 테이블이 담긴다)
from app.core.db import Base, get_engine

if context.config.config_file_name:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

# DB 주소와 외래 키 설정은 앱과 같은 get_engine()을 그대로 쓴다
with get_engine().connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,  # SQLite의 컬럼 변경 제약을 피하는 방식
    )
    with context.begin_transaction():
        context.run_migrations()
