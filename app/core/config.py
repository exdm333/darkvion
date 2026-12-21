from pathlib import Path

from pydantic import Secret, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Config(BaseSettings):
    # bot
    BOT_TOKEN: Secret[str]
    MIRROR_KEY: Secret[str] | None = None
    OWNER_ID: int
    ADMIN_WEBAPP_URL: str = ""
    WEBAPP_TRUST_PROXY: bool = False
    CRYPTO_PAY_TOKEN: Secret[str] | None = None

    @field_validator("CRYPTO_PAY_TOKEN", "MIRROR_KEY")
    @classmethod
    def optional_secret(cls, value):
        return value if value and value.get_secret_value().strip() else None

    # database
    DATABASE_SCHEME: str
    DATABASE_USERNAME: Secret[str]
    DATABASE_PASSWORD: Secret[str]
    DATABASE_HOST: str
    DATABASE_PORT: int
    DATABASE_NAME: str

    # redis
    REDIS_HOST: str
    REDIS_PORT: int
    REDIS_DB: int
    REDIS_PASSWORD: Secret[str]

    # other
    DEFAULT_LOCALE: str

    @property
    def database_url(self) -> str:
        return URL.create(
            drivername=self.DATABASE_SCHEME,
            username=self.DATABASE_USERNAME.get_secret_value(),
            password=self.DATABASE_PASSWORD.get_secret_value(),
            host=self.DATABASE_HOST,
            port=self.DATABASE_PORT,
            database=self.DATABASE_NAME
        ).render_as_string(hide_password=False)

    model_config = SettingsConfigDict(
        env_file=Path(__file__).parents[2] / ".env",
        env_file_encoding="utf-8",
        extra='ignore'
    )


settings = Config()
