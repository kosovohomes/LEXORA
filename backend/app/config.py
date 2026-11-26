from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "LEXORA API"
    app_env: str = "local"
    api_v1_prefix: str = "/v1"
    database_url: str = "postgresql+psycopg://lexora:lexora_dev_only@localhost:5432/lexora"
    default_country: str = "JO"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
