from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ 폴더 (개발 중 데이터 폴더(backend/data/)를 정할 때 사용)
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # 환경 변수 EOGODEOK_DATA_DIR, EOGODEOK_DATABASE_URL, EOGODEOK_TOKEN으로 값 변경 가능
    model_config = SettingsConfigDict(env_prefix="EOGODEOK_")

    data_dir: Path = BACKEND_DIR / "data"
    database_url: str = ""
    # 요청 확인용 토큰. SecretStr이라 출력해도 값이 가려짐
    token: SecretStr = SecretStr("")

    @model_validator(mode="after")
    def set_default_database_url(self):
        # DB 주소를 따로 주지 않으면 데이터 폴더 안의 SQLite 파일을 사용
        if not self.database_url:
            self.database_url = f"sqlite:///{(self.data_dir / 'eogodeok.db').as_posix()}"
        return self


@lru_cache
def get_settings() -> Settings:
    # 한 번 만든 설정을 재사용
    return Settings()
