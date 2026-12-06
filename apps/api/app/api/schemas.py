from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ProcessingStatus

DataOrigin = Literal["mock", "live"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SystemInfo(BaseModel):
    app: str
    version: str
    env: str
    data_origin: DataOrigin
    adapters: dict[str, DataOrigin]


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    database: str


class ZoneOut(ORM):
    code: str
    name: str


class MvisSiteOut(ORM):
    id: str
    station_code: str
    station_name: str
    division_code: str
    section: str | None
    health_status: str
    data_origin: DataOrigin


class TrainPassOut(ORM):
    id: UUID
    external_ref: str
    site_id: str
    train_no: str | None
    direction: str | None
    started_at: datetime
    avg_speed_kmph: float | None
    axle_count: int | None
    vehicle_count: int | None
    severity: int
    status: ProcessingStatus
    data_origin: DataOrigin


class VehicleInTrainOut(BaseModel):
    """One block of the rake strip."""

    id: UUID
    position: int
    vehicle_no: str | None
    stock_type: str | None
    type_code: str | None
    severity: int
    coverage_pct: float | None
    summary_en: str | None
    summary_hi: str | None
    review_status: str
    inspected: bool
    findings: int
    images: int
    id_resolved_by: str | None
    id_flag: Literal["unidentified", "invalid_number", "sources_disagree"] | None


class TrainPassDetailOut(TrainPassOut):
    station_code: str
    station_name: str
    completed_upload_at: datetime | None
    vehicles_inspected: int
    severity_counts: dict[str, int]  # "0".."4" → vehicles
    vehicles: list[VehicleInTrainOut]


class ImageOut(BaseModel):
    id: UUID
    camera_id: str
    view: str
    bogie: int | None
    axle: int | None
    file_name: str
    upload_status: str
    quality_ok: bool | None
    failure_reason: str | None
    url: str | None  # presigned GET; None when the upload never verified


class UserOut(ORM):
    id: UUID
    full_name: str
    designation: str
    role: str
    division_code: str | None
    depot: str | None


class ReviewOut(ORM):
    id: UUID
    reviewer_id: UUID
    reviewer_name: str
    verdict: str
    old_severity: int | None
    new_severity: int | None
    remarks: str | None
    created_at: datetime


class FindingOut(ORM):
    id: UUID
    image_id: UUID | None
    component: str
    defect_type: str
    geometry: dict
    measurement: dict | None
    confidence: float | None
    ai_severity: int
    final_severity: int | None
    severity: int  # effective: human decision if any, else AI
    description_en: str | None
    description_hi: str | None
    model_version: str
    source: Literal["ai", "human"]
    reviews: list[ReviewOut]


class VehicleNeighbourOut(BaseModel):
    id: UUID
    position: int
    severity: int


class VehiclePassDetailOut(BaseModel):
    vehicle: VehicleInTrainOut
    train_pass_id: UUID
    train_no: str | None
    train_external_ref: str
    site_id: str
    station_code: str
    captured_at: datetime
    model_version: str | None
    inspected_at: datetime | None
    id_sources: dict
    data_origin: DataOrigin
    images: list[ImageOut]
    findings: list[FindingOut]
    previous: VehicleNeighbourOut | None
    next: VehicleNeighbourOut | None


class ReviewIn(BaseModel):
    verdict: Literal["confirmed", "severity_changed", "false_positive"]
    new_severity: int | None = Field(None, ge=2, le=4)
    remarks: str | None = Field(None, max_length=2000)


class BboxIn(BaseModel):
    type: Literal["bbox"] = "bbox"
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(gt=0, le=1)
    h: float = Field(gt=0, le=1)


class MissedFindingIn(BaseModel):
    image_id: UUID
    component: str = Field(min_length=1, max_length=40)
    defect_type: str = Field(min_length=1, max_length=60)
    severity: int = Field(ge=2, le=4)
    geometry: BboxIn
    remarks: str | None = Field(None, max_length=2000)


class ReviewResultOut(BaseModel):
    finding_id: UUID
    final_severity: int | None
    vehicle_severity: int
    vehicle_review_status: str
    train_severity: int
