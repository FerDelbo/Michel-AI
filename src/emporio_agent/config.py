"""Configuração central lida de variáveis de ambiente / arquivo .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    # Banco
    postgres_user: str = "emporio"
    postgres_password: SecretStr = SecretStr("emporio")
    postgres_db: str = "emporio"
    postgres_host: str = "localhost"
    postgres_port: int = 5433

    # LLM
    google_api_key: SecretStr | None = None
    llm_model: str = "gemini-flash-latest"

    # Embeddings
    embedding_model: str = "neuralmind/bert-base-portuguese-cased"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password.get_secret_value()}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
