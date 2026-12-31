from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import auth, query, cases, notifications, enforcement, suggested_actions, drafts, attachments, export, ingestion, wiki
from app.services.storage_service import storage_service

@asynccontextmanager
async def lifespan(app: FastAPI):
    await storage_service.ensure_buckets()
    yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan
)

# CORS config
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "*" # Fallback for other dev environments
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix=f"{settings.API_V1_STR}/users", tags=["auth"])
app.include_router(cases.router, prefix=f"{settings.API_V1_STR}/cases", tags=["cases"])
app.include_router(query.router, prefix=f"{settings.API_V1_STR}/query", tags=["query"])
app.include_router(notifications.router, prefix=f"{settings.API_V1_STR}/notifications", tags=["notifications"])
app.include_router(enforcement.router, prefix=f"{settings.API_V1_STR}", tags=["enforcement"])
app.include_router(suggested_actions.router, prefix=f"{settings.API_V1_STR}/cases", tags=["suggested_actions"])
app.include_router(drafts.router, prefix=f"{settings.API_V1_STR}", tags=["drafts"])
app.include_router(attachments.router, prefix=f"{settings.API_V1_STR}/cases", tags=["attachments"])
app.include_router(export.router, prefix=f"{settings.API_V1_STR}/cases", tags=["export"])
app.include_router(ingestion.router, prefix=f"{settings.API_V1_STR}", tags=["ingestion"])
app.include_router(wiki.router, prefix=f"{settings.API_V1_STR}", tags=["wiki"])

@app.get("/health")
def health_check():
    return {"status": "ok"}
