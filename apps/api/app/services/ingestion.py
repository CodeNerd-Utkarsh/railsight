"""Ingestion of MVIS train passes (FR-ING-01..06). Same path for the simulator and real sites."""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.contracts import validation_errors
from app.core.config import get_settings
from app.models import CapturedImage, MvisSite, TrainPass, VehiclePass
from app.models.enums import Direction, ProcessingStatus, UploadStatus
from app.queue import JobQueue
from app.storage import ObjectAlreadyExists, RawImageStore, raw_image_key


class IngestionError(Exception):
    def __init__(self, status_code: int, message: str, errors: list[dict] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.errors = errors or []


@dataclass
class UploadSlot:
    image_id: uuid.UUID
    position: int
    file_name: str
    content_type: str
    url: str


@dataclass
class RegisterResult:
    train_pass: TrainPass
    created: bool
    uploads: list[UploadSlot] = field(default_factory=list)


@dataclass
class CompleteResult:
    train_pass: TrainPass
    images_verified: int
    images_failed: int
    images_missing: int
    jobs_enqueued: int


def _check_semantics(manifest: dict) -> list[dict]:
    errs: list[dict] = []
    positions = [v["position"] for v in manifest["consist"]]
    if len(positions) != len(set(positions)):
        errs.append({"path": "consist", "message": "duplicate vehicle positions"})
    for i, v in enumerate(manifest["consist"]):
        names = [img["file_name"] for img in v["images"]]
        if len(names) != len(set(names)):
            errs.append({"path": f"consist/{i}/images", "message": "duplicate file_name"})
    return errs


async def register_train_pass(
    session: AsyncSession, store: RawImageStore, manifest: dict
) -> RegisterResult:
    errors = validation_errors("manifest.v1", manifest)
    if errors:
        raise IngestionError(422, "manifest does not match manifest.v1", errors)
    if errors := _check_semantics(manifest):
        raise IngestionError(422, "manifest is inconsistent", errors)

    settings = get_settings()
    origin = manifest.get("data_origin", settings.data_origin)
    if origin != settings.data_origin:
        # Mock and live data must never be mixed in one environment (docs §1.1 rule 3).
        raise IngestionError(
            409, f"manifest data_origin={origin!r} but this environment is {settings.data_origin!r}"
        )

    site = await session.get(MvisSite, manifest["site_id"])
    if site is None:
        raise IngestionError(422, f"unknown MVIS site {manifest['site_id']!r}")

    existing = await session.scalar(
        select(TrainPass)
        .where(TrainPass.external_ref == manifest["train_pass_id"])
        .options(selectinload(TrainPass.vehicle_passes).selectinload(VehiclePass.images))
    )
    if existing is not None:
        return RegisterResult(existing, False, await _pending_slots(store, existing))

    tp = TrainPass(
        external_ref=manifest["train_pass_id"],
        site_id=site.id,
        train_no=manifest.get("train_no"),
        rake_ref=manifest.get("rake_ref_fois"),
        direction=Direction(manifest["line"]) if manifest.get("line") else None,
        started_at=datetime.fromisoformat(manifest["captured_at"]),
        avg_speed_kmph=manifest.get("speed_kmph"),
        axle_count=manifest["axle_count"],
        vehicle_count=len(manifest["consist"]),
        status=ProcessingStatus.receiving,
        manifest=manifest,
        data_origin=origin,
    )
    session.add(tp)
    for v in manifest["consist"]:
        vp = VehiclePass(
            train_pass=tp,
            position=v["position"],
            id_sources={
                "claimed_vehicle_no": v.get("vehicle_no"),
                "type_code": v.get("type_code"),
                "stock_type": v.get("stock_type"),
                **(v.get("id_source") or {}),
            },
            data_origin=origin,
        )
        session.add(vp)
        for img in v["images"]:
            key = raw_image_key(
                site.id, manifest["captured_at"], tp.external_ref, v["position"], img["file_name"]
            )
            session.add(
                CapturedImage(
                    vehicle_pass=vp,
                    camera_id=img["camera"],
                    view=img["view"],
                    bogie=img.get("bogie"),
                    axle=img.get("axle"),
                    file_name=img["file_name"],
                    content_type=img.get("content_type", "image/png"),
                    storage_uri=store.uri(key),
                    sha256=img["sha256"].lower(),
                    quality_score=img.get("quality"),
                    upload_status=UploadStatus.pending,
                    data_origin=origin,
                )
            )
    await session.flush()
    await session.refresh(tp, ["vehicle_passes"])
    for vp in tp.vehicle_passes:
        await session.refresh(vp, ["images"])
    slots = await _pending_slots(store, tp)
    await session.commit()
    return RegisterResult(tp, True, slots)


async def _pending_slots(store: RawImageStore, tp: TrainPass) -> list[UploadSlot]:
    slots: list[UploadSlot] = []
    for vp in tp.vehicle_passes:
        for img in vp.images:
            if img.upload_status != UploadStatus.pending:
                continue
            try:
                url = await store.presign_put(store.key_from_uri(img.storage_uri), img.content_type)
            except ObjectAlreadyExists:
                continue  # already uploaded; will be verified on /complete
            slots.append(UploadSlot(img.id, vp.position, img.file_name, img.content_type, url))
    return slots


async def complete_train_pass(
    session: AsyncSession, store: RawImageStore, queue: JobQueue, train_pass_id: uuid.UUID
) -> CompleteResult:
    tp = await session.scalar(
        select(TrainPass)
        .where(TrainPass.id == train_pass_id)
        .options(selectinload(TrainPass.vehicle_passes).selectinload(VehiclePass.images))
    )
    if tp is None:
        raise IngestionError(404, "train pass not found")

    verified = failed = missing = 0
    for vp in tp.vehicle_passes:
        for img in vp.images:
            if img.upload_status == UploadStatus.verified:
                verified += 1
                continue
            res = await store.verify_sha256(store.key_from_uri(img.storage_uri), img.sha256)
            if not res.exists:
                img.upload_status = UploadStatus.failed
                img.failure_reason = "not uploaded"
                missing += 1
            elif not res.sha256_ok:
                img.upload_status = UploadStatus.failed
                img.failure_reason = f"sha256 mismatch (got {res.actual_sha256})"
                failed += 1
            else:
                img.upload_status = UploadStatus.verified
                img.failure_reason = None
                verified += 1

    already_queued = tp.status != ProcessingStatus.receiving
    if not already_queued:
        tp.status = ProcessingStatus.queued
        tp.completed_upload_at = datetime.now(UTC)
    await session.commit()

    jobs = 0
    for vp in tp.vehicle_passes:
        await queue.enqueue_inspection(str(vp.id))  # idempotent by job id
        jobs += 1
    return CompleteResult(tp, verified, failed, missing, jobs)
