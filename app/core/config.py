from collections.abc import Callable
from typing import cast

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.database import PROJECT_DIR


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")
    upstage_api_key: SecretStr


def get_settings() -> Settings:
    env_file = next(
        (directory / ".env" for directory in (PROJECT_DIR, *PROJECT_DIR.parents) if (directory / ".env").is_file()),
        None,
    )
    settings_factory = cast(Callable[..., Settings], Settings)
    return settings_factory(_env_file=env_file, _env_file_encoding="utf-8")
