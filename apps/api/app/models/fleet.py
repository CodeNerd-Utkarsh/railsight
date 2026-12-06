from datetime import date

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, enum_column
from app.models.enums import StockType


class Vehicle(Base, TimestampMixin):
    """Coach / wagon / loco master record. Its history comes from VehiclePass rows."""

    __tablename__ = "vehicle"

    vehicle_no: Mapped[str] = mapped_column(
        String(20), primary_key=True
    )  # 11-digit wagon / coach no.
    stock_type: Mapped[StockType] = mapped_column(enum_column(StockType, 10))
    type_code: Mapped[str | None] = mapped_column(String(20))  # BOXNHL, LWACCW …
    bogie_type: Mapped[str | None] = mapped_column(String(30))  # FIAT, CASNUB 22HS, ICF …
    owning_railway: Mapped[str | None] = mapped_column(String(20))
    base_depot: Mapped[str | None] = mapped_column(String(80))
    rfid_epc: Mapped[str | None] = mapped_column(String(64), unique=True)
    last_roh: Mapped[date | None] = mapped_column(Date)
    last_poh: Mapped[date | None] = mapped_column(Date)
    data_origin: Mapped[str] = mapped_column(String(10), default="mock")
