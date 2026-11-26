from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "LEXORA API"
    app_env: str = "local"
    api_v1_prefix: str = "/v1"
    database_url: str = "postgresql+psycopg://lexora:lexora_dev_only@localhost:5432/lexora"
    default_country: str = "JO"

    # --- Document ingestion storage (Milestone 3.1) ---
    # "local" is the only implemented backend; the storage interface is
    # backend-agnostic so an S3-compatible backend can be added later.
    storage_backend: str = "local"
    # Relative paths resolve against the process working directory.
    storage_root: str = "data/storage"
    max_upload_size_mb: int = 100

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


settings = Settings()
