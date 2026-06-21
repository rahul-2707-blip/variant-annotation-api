"""Application configuration.

Values are read from environment variables (or a local .env file) so the same
code runs against SQLite for quick local development and PostgreSQL in Docker.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SQLite default = zero-setup local run. docker-compose overrides this with
    # a postgresql+psycopg:// URL pointing at the bundled Postgres container.
    database_url: str = "sqlite:///./variants.db"

    # External annotation (MyVariant.info) settings.
    annotation_enabled: bool = True
    myvariant_url: str = "https://myvariant.info/v1"
    myvariant_assembly: str = "hg19"  # MyVariant's default genome build
    annotation_batch_size: int = 100  # variants per batch POST (rate-limit friendly)
    annotation_timeout: float = 30.0


settings = Settings()
