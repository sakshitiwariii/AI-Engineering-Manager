import os
import logging
from contextlib import asynccontextmanager
from pathlib import Path

# Silence GitPython executable warning/error in serverless environments (e.g. Vercel)
os.environ["GIT_PYTHON_REFRESH"] = "quiet"
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.auth import router as auth_router
from api.projects import router as projects_router
from api.repositories import router as repositories_router
from api.analysis import router as analysis_router
from api.reports import router as reports_router
from api.health import router as health_router
from api.exceptions import AppException
from core.config import settings
from core.database import engine, Base

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure upload and repo directories exist
    try:
        Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
        Path(settings.REPO_DIR).mkdir(parents=True, exist_ok=True)
    except Exception as e:
        logger.warning(f"Could not create storage directories: {e}")

    # Initialize tables if database is reachable
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    except Exception as e:
        logger.warning(f"Database initialization warning: {e}")

    logger.info("FastAPI application started successfully")
    yield
    try:
        await engine.dispose()
    except Exception:
        pass
    logger.info("FastAPI application shut down")


app = FastAPI(
    title="AI Engineering Manager API",
    description="Automated AI Engineering Leadership & Codebase Analysis Platform",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$|^https://.*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    origin = request.headers.get("origin", "*")
    headers = {
        **(exc.headers or {}),
        "Access-Control-Allow-Origin": origin if origin != "*" else "*",
        "Access-Control-Allow-Credentials": "true",
    }
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=headers,
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled server error: {exc}")
    origin = request.headers.get("origin", "*")
    headers = {
        "Access-Control-Allow-Origin": origin if origin != "*" else "*",
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Allow-Methods": "*",
        "Access-Control-Allow-Headers": "*",
    }
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": f"Internal Server Error: {str(exc)}"},
        headers=headers,
    )


# Include all routers under /api/v1
api_v1_prefix = "/api/v1"
app.include_router(health_router, prefix=api_v1_prefix)
app.include_router(auth_router, prefix=api_v1_prefix)
app.include_router(projects_router, prefix=api_v1_prefix)
app.include_router(repositories_router, prefix=api_v1_prefix)
app.include_router(analysis_router, prefix=api_v1_prefix)
app.include_router(reports_router, prefix=api_v1_prefix)


@app.get("/")
async def root():
    return {
        "service": "AI Engineering Manager API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/v1/health",
    }
