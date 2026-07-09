from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    couchbase_host: str = Field(alias="COUCHBASE_HOST")
    couchbase_bucket_name: str = Field(default="travel-sample", alias="COUCHBASE_BUCKET_NAME")
    couchbase_scope_name: str = Field(default="inventory", alias="COUCHBASE_SCOPE_NAME")
    couchbase_username: str = Field(alias="COUCHBASE_USERNAME")
    couchbase_password: SecretStr = Field(alias="COUCHBASE_PASSWORD")
    couchbase_connect_timeout_seconds: int = Field(
        default=20, alias="COUCHBASE_CONNECT_TIMEOUT_SECONDS"
    )
    couchbase_query_timeout_seconds: int = Field(default=75, alias="COUCHBASE_QUERY_TIMEOUT_SECONDS")
    couchbase_allow_mutations: bool = Field(default=False, alias="COUCHBASE_ALLOW_MUTATIONS")

    nebius_api_key: SecretStr | None = Field(default=None, alias="NEBIUS_API_KEY")
    nebius_base_url: str = Field(default="https://api.studio.nebius.ai/v1/", alias="NEBIUS_BASE_URL")
    nebius_model: str = Field(
        default="meta-llama/Meta-Llama-3.1-8B-Instruct", alias="NEBIUS_MODEL"
    )

    @property
    def query_context(self) -> str:
        return f"default:`{self.couchbase_bucket_name}`.`{self.couchbase_scope_name}`"

    @property
    def safe_summary(self) -> dict[str, str | bool | int]:
        return {
            "host": self.couchbase_host,
            "bucket": self.couchbase_bucket_name,
            "scope": self.couchbase_scope_name,
            "query_context": self.query_context,
            "allow_mutations": self.couchbase_allow_mutations,
            "query_timeout_seconds": self.couchbase_query_timeout_seconds,
        }


def load_environment(env_file: str | Path | None = None) -> None:
    """Load environment variables from an optional dotenv file."""

    if env_file:
        load_dotenv(Path(env_file), override=False)
    elif Path(".env").exists():
        load_dotenv(".env", override=False)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def require_nebius_api_key() -> str:
    key = os.getenv("NEBIUS_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("Set NEBIUS_API_KEY or OPENAI_API_KEY before running the agent demo.")
    return key

