from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    mongodb_uri: str
    mongodb_database: str = "paperrag"
    google_client_id: str
    google_allowed_domain: str = ""
    frontend_origin: str = "http://localhost:5173"
    session_ttl_hours: int = 168
    openalex_works_url: str = "https://api.openalex.org/works"
    openalex_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    memory_similarity_threshold: float = Field(default=0.70, ge=0.0, le=1.0)
    upload_dir: str = "var/uploads"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
