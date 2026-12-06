from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.routes.train_passes import strip_row
from app.api.schemas import (
    FindingOut,
    ImageOut,
    ReviewOut,
    VehicleNeighbourOut,
    VehiclePassDetailOut,
)
from app.db.session import get_session
from app.models import Finding, MvisSite, Review, VehiclePass
from app.models.enums import UploadStatus
from app.services.inspection import effective_severity
from app.storage import RawImageStore, get_raw_store

router = APIRouter(tags=["vehicle passes"])


def review_out(r: Review) -> ReviewOut:
    return ReviewOut(
        id=r.id,
        reviewer_id=r.reviewer_id,
        reviewer_name=r.reviewer.full_name if r.reviewer else "unknown",
        verdict=r.verdict,
        old_severity=r.old_severity,
        new_severity=r.new_severity,
        remarks=r.remarks,
        created_at=r.created_at,
    )


@router.get("/vehicle-passes/{vehicle_pass_id}", response_model=VehiclePassDetailOut)
async def get_vehicle_pass(
    vehicle_pass_id: UUID,
    session: AsyncSession = Depends(get_session),
    store: RawImageStore = Depends(get_raw_store),
):
    vp = await session.scalar(
        select(VehiclePass)
        .where(VehiclePass.id == vehicle_pass_id)
        .options(
            selectinload(VehiclePass.images),
            selectinload(VehiclePass.findings)
            .selectinload(Finding.reviews)
            .selectinload(Review.reviewer),
            selectinload(VehiclePass.train_pass),
        )
    )
    if vp is None:
        raise HTTPException(404, "vehicle pass not found")
    tp = vp.train_pass
    site = await session.get(MvisSite, tp.site_id)
    entry = next(
        (v for v in tp.manifest.get("consist", []) if v.get("position") == vp.position), {}
    )

    neighbours = (
        await session.execute(
            select(VehiclePass.id, VehiclePass.position, VehiclePass.severity)
            .where(VehiclePass.train_pass_id == tp.id)
            .where(VehiclePass.position.in_([vp.position - 1, vp.position + 1]))
        )
    ).all()
    by_pos = {
        n.position: VehicleNeighbourOut(id=n.id, position=n.position, severity=n.severity)
        for n in neighbours
    }

    images = []
    for img in sorted(vp.images, key=lambda i: i.camera_id):
        verified = img.upload_status == UploadStatus.verified
        images.append(
            ImageOut(
                id=img.id,
                camera_id=img.camera_id,
                view=img.view,
                bogie=img.bogie,
                axle=img.axle,
                file_name=img.file_name,
                upload_status=img.upload_status,
                quality_ok=img.quality_ok,
                failure_reason=img.failure_reason,
                url=await store.presign_get(store.key_from_uri(img.storage_uri))
                if verified
                else None,
            )
        )

    findings = [
        FindingOut(
            id=f.id,
            image_id=f.image_id,
            component=f.component,
            defect_type=f.defect_type,
            geometry=f.geometry or {},
            measurement=f.measurement,
            confidence=f.confidence,
            ai_severity=f.ai_severity,
            final_severity=f.final_severity,
            severity=effective_severity(f),
            description_en=f.description_en,
            description_hi=f.description_hi,
            model_version=f.model_version,
            source=f.source,
            reviews=[review_out(r) for r in sorted(f.reviews, key=lambda r: r.created_at)],
        )
        for f in sorted(vp.findings, key=lambda f: (-effective_severity(f), f.component))
    ]

    return VehiclePassDetailOut(
        vehicle=strip_row(vp, entry),
        train_pass_id=tp.id,
        train_no=tp.train_no,
        train_external_ref=tp.external_ref,
        site_id=tp.site_id,
        station_code=site.station_code if site else "",
        captured_at=tp.started_at,
        model_version=vp.model_version,
        inspected_at=vp.inspected_at,
        id_sources=vp.id_sources or {},
        data_origin=vp.data_origin,
        images=images,
        findings=findings,
        previous=by_pos.get(vp.position - 1),
        next=by_pos.get(vp.position + 1),
    )
