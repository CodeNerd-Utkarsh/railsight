"""Human review of AI findings (FR-REV-01…03).

Reviews are append-only: each one records who decided what, the severity before and after,
and remarks. A finding's final_severity is the latest review's outcome; vehicle and train
roll-ups use final severities.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import AppUser, CapturedImage, Finding, Review, VehiclePass
from app.models.enums import ReviewStatus, ReviewVerdict, Severity
from app.ports import DescriptionProvider, DetectedFinding
from app.services.inspection import effective_severity, refresh_vehicle, rollup_train

HUMAN_MODEL = "human"


class ReviewError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


async def _load_vehicle(session: AsyncSession, vehicle_pass_id: uuid.UUID) -> VehiclePass:
    vp = await session.scalar(
        select(VehiclePass)
        .where(VehiclePass.id == vehicle_pass_id)
        .options(
            selectinload(VehiclePass.images),
            selectinload(VehiclePass.findings).selectinload(Finding.reviews),
        )
        .execution_options(populate_existing=True)
    )
    if vp is None:
        raise ReviewError(404, "vehicle pass not found")
    return vp


def _review_status(vp: VehiclePass) -> ReviewStatus:
    if not vp.findings:
        return vp.review_status
    reviewed = [bool(f.reviews) for f in vp.findings]
    if all(reviewed):
        return ReviewStatus.reviewed
    return ReviewStatus.in_review if any(reviewed) else ReviewStatus.pending


async def _finish(session: AsyncSession, vp: VehiclePass) -> None:
    refresh_vehicle(vp)
    vp.review_status = _review_status(vp)
    await session.flush()
    await rollup_train(session, vp.train_pass_id)
    await session.commit()


async def review_finding(
    session: AsyncSession,
    finding_id: uuid.UUID,
    reviewer: AppUser,
    verdict: ReviewVerdict,
    new_severity: int | None = None,
    remarks: str | None = None,
) -> Finding:
    f = await session.get(Finding, finding_id)
    if f is None:
        raise ReviewError(404, "finding not found")
    if verdict == ReviewVerdict.added_missed:
        raise ReviewError(422, "use POST /vehicle-passes/{id}/findings to add a missed defect")
    old = effective_severity(f)
    if verdict == ReviewVerdict.confirmed:
        result = old
    elif verdict == ReviewVerdict.false_positive:
        result = int(Severity.fine)
    else:  # severity_changed
        if new_severity is None or not Severity.maintenance <= new_severity <= Severity.critical:
            raise ReviewError(422, "severity_changed needs new_severity between 2 and 4")
        result = new_severity
    if verdict == ReviewVerdict.false_positive and not remarks:
        raise ReviewError(422, "a false positive needs remarks (what was actually there)")

    session.add(
        Review(
            finding_id=f.id,
            reviewer_id=reviewer.id,
            verdict=verdict,
            old_severity=old,
            new_severity=result,
            remarks=remarks,
            data_origin=f.data_origin,
        )
    )
    f.final_severity = result
    await session.flush()
    vp = await _load_vehicle(session, f.vehicle_pass_id)
    await _finish(session, vp)
    return f


async def add_missed_finding(
    session: AsyncSession,
    vehicle_pass_id: uuid.UUID,
    reviewer: AppUser,
    image_id: uuid.UUID,
    component: str,
    defect_type: str,
    severity: int,
    geometry: dict,
    remarks: str | None = None,
    describer: DescriptionProvider | None = None,
) -> Finding:
    vp = await _load_vehicle(session, vehicle_pass_id)
    img = await session.get(CapturedImage, image_id)
    if img is None or img.vehicle_pass_id != vp.id:
        raise ReviewError(422, "image does not belong to this vehicle pass")
    if not Severity.maintenance <= severity <= Severity.critical:
        raise ReviewError(422, "severity must be between 2 and 4")

    text = {"en": remarks, "hi": None}
    if describer is not None:
        det = DetectedFinding(component, defect_type, geometry, 1.0, severity)
        ctx = {"view": str(img.view), "bogie": img.bogie, "severity": severity}
        text = await describer.describe(det, ctx)
    f = Finding(
        vehicle_pass_id=vp.id,
        image_id=img.id,
        component=component,
        defect_type=defect_type,
        geometry=geometry,
        confidence=None,
        ai_severity=severity,
        final_severity=severity,
        description_en=text.get("en"),
        description_hi=text.get("hi"),
        model_version=HUMAN_MODEL,
        source="human",
        data_origin=vp.data_origin,
    )
    session.add(f)
    await session.flush()
    session.add(
        Review(
            finding_id=f.id,
            reviewer_id=reviewer.id,
            verdict=ReviewVerdict.added_missed,
            old_severity=None,
            new_severity=severity,
            remarks=remarks,
            data_origin=vp.data_origin,
        )
    )
    await session.flush()
    vp = await _load_vehicle(session, vp.id)
    await _finish(session, vp)
    return f
