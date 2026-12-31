from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.agent.limits import BodyLimit
from app.config import settings
from app.routers import agent, auth, case_files, query, cases, notifications, enforcement, suggested_actions, drafts, attachments, export, ingestion, wiki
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

@app.exception_handler(RequestValidationError)
async def without_submitted_values(request, exc: RequestValidationError):
    # A validation error otherwise repeats what was sent, which can be patient data
    errors = [{key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)

# Added before CORS, so that it runs inside it and a 413 still has the CORS header
app.add_middleware(BodyLimit)

# CORS config
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.CORS_ORIGINS.split(",")],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agent.router, prefix=f"{settings.API_V1_STR}/agent")
app.include_router(case_files.router, prefix=f"{settings.API_V1_STR}/case-files")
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
