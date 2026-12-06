from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SystemInfo(BaseModel):
    app: str
    version: str
    env: str
    data_origin: str
    adapters: dict[str, str]


class HealthOut(BaseModel):
    status: str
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
    data_origin: str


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
    status: str
    data_origin: str
