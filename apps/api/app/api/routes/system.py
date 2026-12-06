from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.api.schemas import HealthOut, SystemInfo
from app.core.config import get_settings
from app.db.session import get_session

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthOut)
async def health(session: AsyncSession = Depends(get_session)) -> HealthOut:
    try:
        await session.execute(text("SELECT 1"))
        db = "ok"
    except Exception:  # noqa: BLE001 — health must report, not raise
        db = "unavailable"
    return HealthOut(status="ok" if db == "ok" else "degraded", database=db)


@router.get("/system/info", response_model=SystemInfo)
async def system_info() -> SystemInfo:
    s = get_settings()
    return SystemInfo(
        app="RailSight",
        version=__version__,
        env=s.env,
        data_origin=s.data_origin,
        adapters={k: str(v) for k, v in s.adapter_modes().items()},
    )
