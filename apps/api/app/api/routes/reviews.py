from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user
from app.api.schemas import MissedFindingIn, ReviewIn, ReviewResultOut
from app.db.session import get_session
from app.models import AppUser, Finding, TrainPass, VehiclePass
from app.models.enums import ReviewVerdict
from app.ports.registry import get_adapter
from app.services.reviews import ReviewError, add_missed_finding, review_finding

router = APIRouter(tags=["reviews"])


async def _result(session: AsyncSession, f: Finding) -> ReviewResultOut:
    vp = await session.get(VehiclePass, f.vehicle_pass_id)
    tp = await session.get(TrainPass, vp.train_pass_id)
    return ReviewResultOut(
        finding_id=f.id,
        final_severity=f.final_severity,
        vehicle_severity=vp.severity,
        vehicle_review_status=vp.review_status,
        train_severity=tp.severity,
    )


@router.post("/findings/{finding_id}/reviews", response_model=ReviewResultOut, status_code=201)
async def post_review(
    finding_id: UUID,
    body: ReviewIn,
    user: AppUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    try:
        f = await review_finding(
            session, finding_id, user, ReviewVerdict(body.verdict), body.new_severity, body.remarks
        )
    except ReviewError as e:
        raise HTTPException(e.status_code, e.message) from e
    return await _result(session, f)


@router.post(
    "/vehicle-passes/{vehicle_pass_id}/findings", response_model=ReviewResultOut, status_code=201
)
async def post_missed_finding(
    vehicle_pass_id: UUID,
    body: MissedFindingIn,
    user: AppUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    try:
        f = await add_missed_finding(
            session,
            vehicle_pass_id,
            user,
            body.image_id,
            body.component,
            body.defect_type,
            body.severity,
            body.geometry.model_dump(),
            body.remarks,
            describer=get_adapter("description"),
        )
    except ReviewError as e:
        raise HTTPException(e.status_code, e.message) from e
    return await _result(session, f)
