from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db

router = APIRouter()


@router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "cost-optimizer-api"}


@router.get("/health/ready")
async def readiness_check(db: AsyncSession = Depends(get_db, scope="function")):
    await db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}
