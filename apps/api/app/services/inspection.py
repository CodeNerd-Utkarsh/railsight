"""Inspection pipeline for one vehicle pass (FR-INS-01…06).

    verified images → InferenceProvider → contract check (inference-result.v1)
                    → severity rules → DescriptionProvider (EN/HI)
                    → findings upsert → vehicle roll-up → train roll-up

Retry-safe (FR-INS-06): a re-run matches its AI findings to the previous run's by
(image, component, defect, occurrence) and updates them in place, so reviews stay attached.
AI findings the new run no longer reports are deleted, unless a human has reviewed them.
Human-added findings (source='human') are never touched.
"""

import collections
import logging
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.contracts import validation_errors
from app.domain.severity import rule_severity, train_severity, vehicle_severity
from app.models import CapturedImage, Finding, TrainPass, VehiclePass
from app.models.enums import ProcessingStatus, UploadStatus
from app.ports import DescriptionProvider, InferenceProvider, InferenceResult

log = logging.getLogger("railsight.inspection")


class VehiclePassNotFound(LookupError):
    pass


@dataclass
class InspectionOutcome:
    vehicle_pass_id: str
    severity: int
    coverage_pct: float
    views_expected: int
    views_inspected: int
    findings: int
    train_status: str
    train_severity: int


def effective_severity(f: Finding) -> int:
    """Human decision wins over the AI's (set by reviews, #10)."""
    return f.final_severity if f.final_severity is not None else f.ai_severity


def _result_document(r: InferenceResult) -> dict:
    return {
        "model_version": r.model_version,
        "quality_ok": r.quality_ok,
        "findings": [asdict(f) for f in r.findings],
    }


def _summary(vp_findings: list[Finding], inspected: int, expected: int) -> tuple[str, str]:
    # Findings a reviewer marked as false positive (final severity Fine) do not headline.
    vp_findings = [f for f in vp_findings if effective_severity(f) >= 2]
    missing = expected - inspected
    gap_en = f" {missing} of {expected} views not inspected." if missing else ""
    gap_hi = f" {expected} में से {missing} दृश्य जाँचे नहीं जा सके।" if missing else ""
    if not vp_findings:
        if not inspected:
            return (
                "Not inspected: no usable images.",
                "जाँच नहीं हुई: कोई उपयोगी चित्र नहीं।",
            )
        return (
            f"No defects found on {inspected} views.{gap_en}",
            f"{inspected} दृश्यों में कोई दोष नहीं मिला।{gap_hi}",
        )
    top = max(vp_findings, key=effective_severity)
    n = len(vp_findings)
    more_en = f" (+{n - 1} more)" if n > 1 else ""
    more_hi = f" (+{n - 1} और)" if n > 1 else ""
    return (
        f"{top.description_en or top.defect_type}{more_en}{gap_en}",
        f"{top.description_hi or top.defect_type}{more_hi}{gap_hi}",
    )


async def inspect_vehicle_pass(
    session: AsyncSession,
    vehicle_pass_id: uuid.UUID,
    inference: InferenceProvider,
    describer: DescriptionProvider,
) -> InspectionOutcome:
    vp = await session.scalar(
        select(VehiclePass)
        .where(VehiclePass.id == vehicle_pass_id)
        .options(
            selectinload(VehiclePass.images),
            selectinload(VehiclePass.findings).selectinload(Finding.reviews),
            selectinload(VehiclePass.train_pass),
        )
    )
    if vp is None:
        raise VehiclePassNotFound(str(vehicle_pass_id))
    tp = vp.train_pass
    entry = next(
        (v for v in tp.manifest.get("consist", []) if v.get("position") == vp.position), {}
    )
    stock_type = entry.get("stock_type")

    previous: dict[tuple, Finding] = {}
    counts: collections.Counter = collections.Counter()
    for f in sorted(
        (f for f in vp.findings if f.source == "ai"), key=lambda f: (str(f.image_id), f.created_at)
    ):
        k = (f.image_id, f.component, f.defect_type)
        previous[(*k, counts[k])] = f
        counts[k] += 1

    seen: set[tuple] = set()
    occurrences: collections.Counter = collections.Counter()
    model_versions: set[str] = set()
    expected = len(vp.images)
    inspected = 0

    images: list[CapturedImage] = sorted(vp.images, key=lambda i: i.camera_id)
    for img in images:
        if img.upload_status != UploadStatus.verified:
            img.quality_ok = False  # missing / tampered upload → view not inspected
            continue
        context = {
            "camera": img.camera_id,
            "view": str(img.view),
            "bogie": img.bogie,
            "axle": img.axle,
            "stock_type": stock_type,
            "vehicle_no": vp.vehicle_no,
        }
        result = await inference.inspect_image(img.storage_uri, context)
        if errors := validation_errors("inference-result.v1", _result_document(result)):
            log.error("inference result for %s breaks the contract: %s", img.storage_uri, errors)
            img.quality_ok = False  # never trust a malformed result; view not inspected
            continue
        model_versions.add(result.model_version)
        img.quality_ok = result.quality_ok
        if not result.quality_ok:
            continue  # FR-INS-03: findings on an image that failed the quality gate are ignored
        inspected += 1

        for det in result.findings:
            severity = rule_severity(det.component, det.defect_type, det.severity)
            text = await describer.describe(det, {**context, "severity": severity})
            k = (img.id, det.component, det.defect_type)
            key = (*k, occurrences[k])
            occurrences[k] += 1
            f = previous.get(key)
            if f is None:
                f = Finding(image_id=img.id, source="ai", data_origin=vp.data_origin)
                vp.findings.append(f)
            f.component = det.component
            f.defect_type = det.defect_type
            f.geometry = det.geometry
            f.measurement = det.measurement
            f.confidence = det.confidence
            f.ai_severity = severity
            f.description_en = text.get("en")
            f.description_hi = text.get("hi")
            f.model_version = result.model_version
            seen.add(key)

    for key, f in previous.items():
        if key not in seen and not f.reviews:
            vp.findings.remove(f)
            await session.delete(f)

    refresh_vehicle(vp)
    vp.model_version = ",".join(sorted(model_versions)) or None
    vp.inspected_at = datetime.now(UTC)
    await session.flush()
    tp = await rollup_train(session, tp.id)
    await session.commit()

    return InspectionOutcome(
        vehicle_pass_id=str(vp.id),
        severity=vp.severity,
        coverage_pct=vp.coverage_pct,
        views_expected=expected,
        views_inspected=inspected,
        findings=len(vp.findings),
        train_status=str(tp.status),
        train_severity=tp.severity,
    )


def refresh_vehicle(vp: VehiclePass) -> None:
    """Coverage, severity and summary from the vehicle's images and (final) findings.
    Used after inspection and after every review (FR-REV-03). Needs images + findings loaded."""
    expected = len(vp.images)
    inspected = sum(img.quality_ok is True for img in vp.images)
    findings = list(vp.findings)
    vp.coverage_pct = round(100.0 * inspected / expected, 1) if expected else 0.0
    vp.severity = vehicle_severity(
        (effective_severity(f) for f in findings),
        all_views_inspected=expected > 0 and inspected == expected,
    )
    vp.summary_en, vp.summary_hi = _summary(
        sorted(findings, key=effective_severity, reverse=True), inspected, expected
    )


async def rollup_train(session: AsyncSession, train_pass_id: uuid.UUID) -> TrainPass:
    """Train severity/status from its vehicles. Takes a row lock so concurrent vehicle jobs
    and reviews serialise here, and the last one to commit sees every vehicle's result.
    Call after flushing the vehicle's changes; the caller commits."""
    tp = await session.scalar(
        select(TrainPass)
        .where(TrainPass.id == train_pass_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    rows = (
        await session.execute(
            select(VehiclePass.severity, VehiclePass.inspected_at).where(
                VehiclePass.train_pass_id == train_pass_id
            )
        )
    ).all()
    tp.severity = train_severity(r.severity for r in rows)
    if all(r.inspected_at is not None for r in rows):
        tp.status = ProcessingStatus.complete
    elif tp.status in (ProcessingStatus.receiving, ProcessingStatus.queued):
        tp.status = ProcessingStatus.inspecting
    return tp
