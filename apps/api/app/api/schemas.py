from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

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
