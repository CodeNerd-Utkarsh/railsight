from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.schemas import TrainPassDetailOut, TrainPassOut, VehicleInTrainOut
from app.db.session import get_session
from app.models import MvisSite, TrainPass, VehiclePass

router = APIRouter(tags=["train passes"])


def _id_flag(vp: VehiclePass) -> str | None:
    info = vp.id_sources or {}
    if vp.vehicle_no is None:
        return "unidentified"
    if info.get("id_invalid"):
        return "invalid_number"
    if info.get("sources_agree") is False:
        return "sources_disagree"
    return None


def strip_row(vp: VehiclePass, entry: dict) -> VehicleInTrainOut:
    """One rake-strip block. Needs vp.images and vp.findings loaded."""
    return VehicleInTrainOut(
        id=vp.id,
        position=vp.position,
        vehicle_no=vp.vehicle_no or (vp.id_sources or {}).get("claimed_vehicle_no"),
        stock_type=entry.get("stock_type"),
        type_code=entry.get("type_code"),
        severity=vp.severity,
        coverage_pct=vp.coverage_pct,
        summary_en=vp.summary_en,
        summary_hi=vp.summary_hi,
        review_status=vp.review_status,
        inspected=vp.inspected_at is not None,
        findings=len(vp.findings),
        images=len(vp.images),
        id_resolved_by=(vp.id_sources or {}).get("resolved_by"),
        id_flag=_id_flag(vp),
    )


@router.get("/train-passes/{train_pass_id}", response_model=TrainPassDetailOut)
async def get_train_pass(train_pass_id: UUID, session: AsyncSession = Depends(get_session)):
    tp = await session.scalar(
        select(TrainPass)
        .where(TrainPass.id == train_pass_id)
        .options(
            selectinload(TrainPass.vehicle_passes).selectinload(VehiclePass.images),
            selectinload(TrainPass.vehicle_passes).selectinload(VehiclePass.findings),
        )
    )
    if tp is None:
        raise HTTPException(404, "train pass not found")
    site = await session.get(MvisSite, tp.site_id)
    by_pos = {v.get("position"): v for v in tp.manifest.get("consist", [])}

    vehicles = []
    counts = {str(s): 0 for s in range(5)}
    for vp in sorted(tp.vehicle_passes, key=lambda v: v.position):
        counts[str(vp.severity)] = counts.get(str(vp.severity), 0) + 1
        vehicles.append(strip_row(vp, by_pos.get(vp.position, {})))
    base = TrainPassOut.model_validate(tp).model_dump()
    return TrainPassDetailOut(
        **base,
        station_code=site.station_code if site else "",
        station_name=site.station_name if site else "",
        completed_upload_at=tp.completed_upload_at,
        vehicles_inspected=sum(v.inspected for v in vehicles),
        severity_counts=counts,
        vehicles=vehicles,
    )
