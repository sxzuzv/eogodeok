import pytest

from app.core.config import BACKEND_DIR, Settings, get_settings


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    # 내 컴퓨터에 설정된 환경 변수가 테스트 결과를 바꾸지 않게 지운다
    monkeypatch.delenv("EOGODEOK_DATA_DIR", raising=False)
    monkeypatch.delenv("EOGODEOK_DATABASE_URL", raising=False)


def test_default_settings():
    settings = Settings()

    assert settings.data_dir == BACKEND_DIR / "data"
    assert settings.database_url == f"sqlite:///{BACKEND_DIR.as_posix()}/data/eogodeok.db"


def test_data_dir_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("EOGODEOK_DATA_DIR", str(tmp_path))

    settings = Settings()

    assert settings.data_dir == tmp_path
    assert settings.database_url == f"sqlite:///{tmp_path.as_posix()}/eogodeok.db"


def test_database_url_from_env(monkeypatch):
    monkeypatch.setenv("EOGODEOK_DATABASE_URL", "sqlite:///other.db")

    assert Settings().database_url == "sqlite:///other.db"


def test_ignores_env_without_prefix(monkeypatch):
    # 다른 프로젝트에서 쓰는 DATABASE_URL을 가져다 쓰지 않는다
    monkeypatch.setenv("DATABASE_URL", "postgresql://other-project")

    assert Settings().database_url.startswith("sqlite:///")


def test_get_settings_returns_same_object():
    assert get_settings() is get_settings()
