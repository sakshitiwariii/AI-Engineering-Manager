"""
Django settings for AI Engineering Manager backend.
"""
import os
from pathlib import Path

from decouple import Csv, config as _default_config

BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env from project root (one level up from backend/)
_env_file = BASE_DIR.parent / ".env"
if _env_file.exists():
    from decouple import AutoConfig
    config = AutoConfig(search_path=str(_env_file.parent))
else:
    config = _default_config

SECRET_KEY = config("SECRET_KEY", default="django-insecure-change-me-in-production")
DEBUG = config("DEBUG", default=True, cast=bool)

ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="*", cast=Csv())

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "rest_framework_simplejwt",
    "corsheaders",
    "api",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "core.urls"

db_url = config("DATABASE_URL", default="postgresql://postgres:Ayushi@localhost:5432/ai_engineering_manager")
if "://" in db_url:
    # strip driver like postgresql+asyncpg://
    clean_url = db_url.replace("postgresql+asyncpg://", "postgresql://")
    import urllib.parse
    parsed_db = urllib.parse.urlparse(clean_url)
    db_name = parsed_db.path.lstrip("/") or "ai_engineering_manager"
    db_user = parsed_db.username or "postgres"
    db_pass = parsed_db.password or "Ayushi"
    db_host = parsed_db.hostname or "localhost"
    db_port = str(parsed_db.port or 5432)
else:
    db_name = config("DB_NAME", default="ai_engineering_manager")
    db_user = config("DB_USER", default="postgres")
    db_pass = config("DB_PASSWORD", default="Ayushi")
    db_host = config("DB_HOST", default="localhost")
    db_port = config("DB_PORT", default="5432")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": db_name,
        "USER": db_user,
        "PASSWORD": db_pass,
        "HOST": db_host,
        "PORT": db_port,
    }
}

# JWT Authentication
from datetime import timedelta

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=24),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "EXCEPTION_HANDLER": "api.exceptions.custom_exception_handler",
}

# CORS
cors_raw = config("CORS_ORIGINS", default="http://localhost:3000")
if isinstance(cors_raw, str):
    import json
    try:
        CORS_ALLOWED_ORIGINS = json.loads(cors_raw)
    except Exception:
        CORS_ALLOWED_ORIGINS = [item.strip().strip("[]'\"") for item in cors_raw.split(",") if item.strip()]
else:
    CORS_ALLOWED_ORIGINS = ["http://localhost:3000"]

CORS_ALLOW_CREDENTIALS = True

# File storage
UPLOAD_DIR = Path(config("UPLOAD_DIR", default="C:/ai_engineering_manager/uploads"))
REPO_DIR = Path(config("REPO_DIR", default="C:/ai_engineering_manager/repos"))
MAX_UPLOAD_SIZE_MB = config("MAX_UPLOAD_SIZE_MB", default=100, cast=int)

# LLM (Gemini via OpenAI-compatible endpoint)
# Prefer GEMINI_API_KEY; fall back to OPENAI_API_KEY for backward compatibility
_gemini_key = config("GEMINI_API_KEY", default="")
if not _gemini_key:
    _gemini_key = config("OPENAI_API_KEY", default="")
GEMINI_API_KEY = _gemini_key
GEMINI_MODEL = config("OPENAI_MODEL", default="gemini-2.5-flash")
GEMINI_BASE_URL = config(
    "GEMINI_BASE_URL",
    default="https://generativelanguage.googleapis.com/v1beta/openai/",
)
LLM_TIMEOUT = config("LLM_TIMEOUT", default=120, cast=int)
LLM_MAX_RETRIES = config("LLM_MAX_RETRIES", default=3, cast=int)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "api.User"

USE_TZ = True
TIME_ZONE = "UTC"
