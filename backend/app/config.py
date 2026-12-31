from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "ArogyaOne API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Auth
    SUPABASE_URL: str = ""
    ADMIN_USER_IDS: str = ""  # comma-separated Supabase user ids
    # comma-separated; 5173 is the legacy web app, 5555 the Flutter web app
    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5555,http://127.0.0.1:5555"
    )

    # POST /agent. Sarvam allows 60 calls a minute, and one turn makes about five
    AGENT_PER_IP_PER_MINUTE: int = Field(6, gt=0)
    AGENT_PER_IP_PER_DAY: int = Field(100, gt=0)
    AGENT_TOTAL_PER_MINUTE: int = Field(10, gt=0)
    
    # DB
    POSTGRES_USER: str = "arogyaone"
    POSTGRES_PASSWORD: str = Field("", repr=False)
    POSTGRES_DB: str = "arogyaone"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432

    # LLM
    SARVAM_API_KEY: str = Field("", repr=False)
    SARVAM_BASE_URL: str = "https://api.sarvam.ai/v2"
    SARVAM_MODEL: str = "sarvam-105b"
    SARVAM_EMBEDDING_MODEL: str = "embeddinggemma-2"
    
    # MinIO
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = Field("", repr=False)
    MINIO_SECRET_KEY: str = Field("", repr=False)
    MINIO_USE_SSL: bool = False
    MINIO_ATTACHMENTS_BUCKET: str = "arogyaone-attachments"
    MINIO_EXPORTS_BUCKET: str = "arogyaone-exports"

    # Phase 5 — Firecrawl
    FIRECRAWL_API_KEY: str = Field("", repr=False)
    FIRECRAWL_WHITELIST: str = "indiankanoon.org,mohfw.gov.in,nmc.org.in,irdai.gov.in,consumeraffairs.nic.in,edaakhil.nic.in"

    # Phase 5 — CRAG Thresholds
    CRAG_ACCEPT_THRESHOLD: float = 0.7
    CRAG_UNCERTAIN_THRESHOLD: float = 0.4
    RETRIEVAL_TOP_K: int = 20
    CONTEXT_TOP_N: int = 8
    COARSE_TOP_K: int = 5
    
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    @field_validator("SUPABASE_URL")
    @classmethod
    def _drop_trailing_slash(cls, url: str) -> str:
        # Token issuers are compared exactly, and paths are appended to this
        return url.rstrip("/")

settings = Settings()
