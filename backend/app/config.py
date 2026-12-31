from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "NyayaSwasth API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Auth
    SUPABASE_URL: str = ""
    ADMIN_USER_IDS: str = ""  # comma-separated Supabase user ids
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"  # comma-separated
    
    # DB
    POSTGRES_USER: str = "nyaya"
    POSTGRES_PASSWORD: str = "nyaya_dev"
    POSTGRES_DB: str = "nyayaswasth"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    
    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    
    # LLM
    NVIDIA_NIM_API_KEY: str = ""
    NIM_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    SARVAM_API_KEY: str = ""
    SARVAM_BASE_URL: str = "https://api.sarvam.ai/v2"
    SARVAM_MODEL: str = "sarvam-105b"
    
    # MinIO
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_USE_SSL: bool = False
    MINIO_ATTACHMENTS_BUCKET: str = "nyayaswasth-attachments"
    MINIO_EXPORTS_BUCKET: str = "nyayaswasth-exports"

    # Phase 5 — Qdrant
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_COLLECTION: str = "nyayaswasth_chunks"

    # Phase 5 — NIM Embeddings & Reranker
    NVIDIA_NIM_EMBEDDING_MODEL: str = "nvidia/nv-embedqa-e5-v5"
    NVIDIA_NIM_RERANKER_MODEL: str = "nvidia/rerank-qa-mistral-4b"

    # Phase 5 — Firecrawl
    FIRECRAWL_API_KEY: str = ""
    FIRECRAWL_WHITELIST: str = "indiankanoon.org,mohfw.gov.in,nmc.org.in,irdai.gov.in,consumeraffairs.nic.in,edaakhil.nic.in"

    # Phase 5 — CRAG Thresholds
    CRAG_ACCEPT_THRESHOLD: float = 0.7
    CRAG_UNCERTAIN_THRESHOLD: float = 0.4
    RETRIEVAL_TOP_K: int = 20
    RERANK_TOP_N: int = 8
    COARSE_TOP_K: int = 5
    
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

settings = Settings()
