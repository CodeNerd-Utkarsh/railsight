import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, TimestampMixin, enum_column
from app.models.enums import (
    Direction,
    ImageView,
    ProcessingStatus,
    ReviewStatus,
    ReviewVerdict,
    Severity,
    UploadStatus,
)


class TrainPass(Base, TimestampMixin):
    """One train passing one MVIS site."""

    __tablename__ = "train_pass"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    external_ref: Mapped[str] = mapped_column(String(80), unique=True)  # id from the manifest
    site_id: Mapped[str] = mapped_column(ForeignKey("mvis_site.id"), index=True)
    train_no: Mapped[str | None] = mapped_column(String(10), index=True)
    rake_ref: Mapped[str | None] = mapped_column(String(40))
    direction: Mapped[Direction | None] = mapped_column(enum_column(Direction, 4))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    avg_speed_kmph: Mapped[float | None] = mapped_column(Float)
    axle_count: Mapped[int | None] = mapped_column(Integer)
    vehicle_count: Mapped[int | None] = mapped_column(Integer)
    consist_match: Mapped[str] = mapped_column(String(20), default="unknown")
    severity: Mapped[int] = mapped_column(Integer, default=Severity.not_inspected)
    status: Mapped[ProcessingStatus] = mapped_column(
        enum_column(ProcessingStatus), default=ProcessingStatus.receiving
    )
    manifest: Mapped[dict] = mapped_column(JSONType, default=dict)
    completed_upload_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    data_origin: Mapped[str] = mapped_column(String(10), default="mock")

    vehicle_passes: Mapped[list["VehiclePass"]] = relationship(back_populates="train_pass")


class VehiclePass(Base, TimestampMixin):
    """Inspection bundle: one vehicle within one train pass."""

    __tablename__ = "vehicle_pass"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    train_pass_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("train_pass.id"), index=True)
    vehicle_no: Mapped[str | None] = mapped_column(ForeignKey("vehicle.vehicle_no"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    orientation: Mapped[str | None] = mapped_column(String(10))
    id_sources: Mapped[dict] = mapped_column(JSONType, default=dict)  # rfid / ocr / consist
    coverage_pct: Mapped[float | None] = mapped_column(Float)
    severity: Mapped[int] = mapped_column(Integer, default=Severity.not_inspected)
    summary_en: Mapped[str | None] = mapped_column(Text)
    summary_hi: Mapped[str | None] = mapped_column(Text)
    review_status: Mapped[ReviewStatus] = mapped_column(
        enum_column(ReviewStatus), default=ReviewStatus.pending
    )
    inspected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    model_version: Mapped[str | None] = mapped_column(String(60))
    data_origin: Mapped[str] = mapped_column(String(10), default="mock")

    train_pass: Mapped[TrainPass] = relationship(back_populates="vehicle_passes")
    images: Mapped[list["CapturedImage"]] = relationship(back_populates="vehicle_pass")
    findings: Mapped[list["Finding"]] = relationship(back_populates="vehicle_pass")


class CapturedImage(Base, TimestampMixin):
    """Raw image reference. The bytes live in object storage and are never modified."""

    __tablename__ = "captured_image"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    vehicle_pass_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicle_pass.id"), index=True)
    camera_id: Mapped[str] = mapped_column(String(40))
    view: Mapped[ImageView] = mapped_column(enum_column(ImageView, 10))
    bogie: Mapped[int | None] = mapped_column(Integer)
    axle: Mapped[int | None] = mapped_column(Integer)
    file_name: Mapped[str] = mapped_column(String(120))
    content_type: Mapped[str] = mapped_column(String(40), default="image/png")
    storage_uri: Mapped[str] = mapped_column(String(500), unique=True)
    sha256: Mapped[str] = mapped_column(String(64))
    upload_status: Mapped[UploadStatus] = mapped_column(
        enum_column(UploadStatus, 10), default=UploadStatus.pending
    )
    failure_reason: Mapped[str | None] = mapped_column(String(200))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    quality_score: Mapped[float | None] = mapped_column(Float)
    quality_ok: Mapped[bool | None] = mapped_column(Boolean)  # None until inspected
    capture_params: Mapped[dict] = mapped_column(JSONType, default=dict)
    data_origin: Mapped[str] = mapped_column(String(10), default="mock")

    vehicle_pass: Mapped[VehiclePass] = relationship(back_populates="images")


class Finding(Base, TimestampMixin):
    __tablename__ = "finding"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    vehicle_pass_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicle_pass.id"), index=True)
    image_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("captured_image.id"))
    component: Mapped[str] = mapped_column(String(40))  # wheelset, spring, brake_block …
    defect_type: Mapped[str] = mapped_column(String(60))
    geometry: Mapped[dict] = mapped_column(JSONType, default=dict)  # normalised bbox/polygon
    measurement: Mapped[dict | None] = mapped_column(JSONType)  # {"value": 12.5, "unit": "mm"}
    confidence: Mapped[float | None] = mapped_column(Float)
    ai_severity: Mapped[int] = mapped_column(Integer)
    final_severity: Mapped[int | None] = mapped_column(Integer)
    description_en: Mapped[str | None] = mapped_column(Text)
    description_hi: Mapped[str | None] = mapped_column(Text)
    model_version: Mapped[str] = mapped_column(String(60))  # "mock-fixture-v1" in mock mode
    source: Mapped[str] = mapped_column(String(10), default="ai")  # ai | human (added_missed)
    data_origin: Mapped[str] = mapped_column(String(10), default="mock")

    vehicle_pass: Mapped[VehiclePass] = relationship(back_populates="findings")
    reviews: Mapped[list["Review"]] = relationship(back_populates="finding")


class Review(Base, TimestampMixin):
    __tablename__ = "review"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    finding_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("finding.id"), index=True)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_user.id"))
    verdict: Mapped[ReviewVerdict] = mapped_column(enum_column(ReviewVerdict))
    old_severity: Mapped[int | None] = mapped_column(Integer)
    new_severity: Mapped[int | None] = mapped_column(Integer)
    remarks: Mapped[str | None] = mapped_column(Text)
    field_photo_uri: Mapped[str | None] = mapped_column(String(500))
    data_origin: Mapped[str] = mapped_column(String(10), default="mock")

    finding: Mapped[Finding] = relationship(back_populates="reviews")
    reviewer: Mapped["AppUser"] = relationship(lazy="joined")  # noqa: F821
