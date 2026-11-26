from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "LEXORA API"
    app_env: str = "local"
    api_v1_prefix: str = "/v1"
    database_url: str = "postgresql+psycopg://lexora:lexora_dev_only@localhost:5432/lexora"
    default_country: str = "JO"

    @field_validator("database_url", mode="before")
    @classmethod
    def _upgrade_bare_postgres_scheme(cls, value: object) -> object:
        """Upgrade bare postgres:// schemes to the SQLAlchemy psycopg 3 dialect.

        Hosted Postgres providers (e.g. the Neon integration on Vercel) inject
        standard ``postgresql://`` URLs. SQLAlchemy loads the installed psycopg
        3 driver only through the explicit ``postgresql+psycopg://`` scheme
        (a bare ``postgresql://`` means psycopg 2, which is not a dependency),
        so the scheme is rewritten here. URLs that already name a dialect are
        left untouched.
        """
        if isinstance(value, str):
            for bare in ("postgresql://", "postgres://"):
                if value.startswith(bare):
                    return "postgresql+psycopg://" + value[len(bare):]
        return value

    # --- Document ingestion storage (Milestone 3.1) ---
    # "local" is the only implemented backend; the storage interface is
    # backend-agnostic so an S3-compatible backend can be added later.
    storage_backend: str = "local"
    # Relative paths resolve against the process working directory.
    storage_root: str = "data/storage"
    max_upload_size_mb: int = 100

    # --- Authentication (Milestone 3.1.1) ---
    # Comma-separated "key_id:role:token" entries (env var LEXORA_API_KEYS).
    # NEVER hardcoded. Empty/missing => the API fails closed (HTTP 503):
    # no anonymous access is possible when authentication is unconfigured.
    api_keys_spec: str = Field(
        default="",
        validation_alias=AliasChoices("LEXORA_API_KEYS", "API_KEYS_SPEC"),
    )

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


settings = Settings()
