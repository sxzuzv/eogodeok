import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.db import get_engine


def test_creates_db_in_data_dir(temp_data_dir):
    with get_engine().connect():
        pass

    assert (temp_data_dir / "eogodeok.db").is_file()


def test_foreign_keys_block_missing_parent():
    with get_engine().begin() as connection:
        connection.execute(text("CREATE TABLE parent (id INTEGER PRIMARY KEY)"))
        connection.execute(
            text("CREATE TABLE child (parent_id INTEGER REFERENCES parent (id))")
        )

    # 없는 부모를 가리키는 데이터는 저장되면 안 된다
    with pytest.raises(IntegrityError):
        with get_engine().begin() as connection:
            connection.execute(text("INSERT INTO child (parent_id) VALUES (999)"))
