from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import MvisSiteOut, TrainPassOut, UserOut, ZoneOut
from app.db.session import get_session
from app.models import AppUser, MvisSite, TrainPass, Zone

router = APIRouter(tags=["catalog"])


@router.get("/zones", response_model=list[ZoneOut])
async def list_zones(session: AsyncSession = Depends(get_session)):
    return (await session.scalars(select(Zone).order_by(Zone.code))).all()


@router.get("/sites", response_model=list[MvisSiteOut])
async def list_sites(session: AsyncSession = Depends(get_session)):
    return (await session.scalars(select(MvisSite).order_by(MvisSite.id))).all()


@router.get("/train-passes", response_model=list[TrainPassOut])
async def list_train_passes(
    limit: int = Query(50, le=200), session: AsyncSession = Depends(get_session)
):
    stmt = select(TrainPass).order_by(TrainPass.started_at.desc()).limit(limit)
    return (await session.scalars(stmt)).all()


@router.get("/users", response_model=list[UserOut])
async def list_users(session: AsyncSession = Depends(get_session)):
    """Phase 0: the people the UI can act as. Replaced by login in #14."""
    return (await session.scalars(select(AppUser).order_by(AppUser.full_name))).all()
