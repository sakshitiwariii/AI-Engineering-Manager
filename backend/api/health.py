from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from models.schemas import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    db_connected = False
    db_error = None
    try:
        await db.execute(text("SELECT 1"))
        db_connected = True
    except Exception as e:
        db_error = str(e)

    return {
        "status": "ok" if db_connected else "degraded",
        "database": "connected" if db_connected else f"error: {db_error}",
        "version": "1.0.0",
        "service": "ai-engineering-manager-fastapi",
    }
