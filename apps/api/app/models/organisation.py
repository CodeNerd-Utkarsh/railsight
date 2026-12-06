import uuid

from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, TimestampMixin, enum_column
from app.models.enums import UserRole


class Zone(Base, TimestampMixin):
    """IR zonal railway (NR, NFR, SECR …) or a corporation such as DFCCIL."""

    __tablename__ = "zone"

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    divisions: Mapped[list["Division"]] = relationship(back_populates="zone")


class Division(Base, TimestampMixin):
    __tablename__ = "division"

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    zone_code: Mapped[str] = mapped_column(ForeignKey("zone.code"))
    zone: Mapped[Zone] = relationship(back_populates="divisions")


class MvisSite(Base, TimestampMixin):
    """A wayside MVIS camera station (real or simulated)."""

    __tablename__ = "mvis_site"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)  # e.g. MVIS-NR-DLI-01
    station_code: Mapped[str] = mapped_column(String(10), index=True)
    station_name: Mapped[str] = mapped_column(String(120))
    division_code: Mapped[str] = mapped_column(ForeignKey("division.code"))
    section: Mapped[str | None] = mapped_column(String(120))
    km_post: Mapped[str | None] = mapped_column(String(20))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    rig_config: Mapped[dict] = mapped_column(JSONType, default=dict)
    health_status: Mapped[str] = mapped_column(String(20), default="unknown")
    data_origin: Mapped[str] = mapped_column(String(10), default="mock")

    division: Mapped[Division] = relationship()


class AppUser(Base, TimestampMixin):
    __tablename__ = "app_user"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    designation: Mapped[str] = mapped_column(String(80))
    role: Mapped[UserRole] = mapped_column(enum_column(UserRole, 20))
    zone_code: Mapped[str | None] = mapped_column(ForeignKey("zone.code"))
    division_code: Mapped[str | None] = mapped_column(ForeignKey("division.code"))
    depot: Mapped[str | None] = mapped_column(String(80))
    data_origin: Mapped[str] = mapped_column(String(10), default="mock")
