import pytest

from app.core.config import get_settings
from app.core.db import get_engine


@pytest.fixture(autouse=True)
def temp_data_dir(monkeypatch, tmp_path):
    # 모든 테스트는 임시 폴더를 쓴다. 실제 앱 데이터를 건드리지 않는다
    data_dir = tmp_path / "data"
    monkeypatch.setenv("EOGODEOK_DATA_DIR", str(data_dir))
    monkeypatch.delenv("EOGODEOK_DATABASE_URL", raising=False)
    monkeypatch.delenv("EOGODEOK_TOKEN", raising=False)
    get_settings.cache_clear()
    get_engine.cache_clear()

    yield data_dir

    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_settings.cache_clear()
    get_engine.cache_clear()
