from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str
    staff_password: str = Field(min_length=8)
    jwt_secret: str = Field(min_length=32)
    jwt_expire_minutes: int = 12 * 60
    clinic_timezone: str = "Asia/Kolkata"
    default_consult_minutes: float = 8.0
    consult_sample_size: int = 10

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.clinic_timezone)


@lru_cache
def get_settings() -> Settings:
    return Settings()
