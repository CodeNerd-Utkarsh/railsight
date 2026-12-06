"""Import every model so Alembic autogenerate and metadata.create_all see them."""

from app.models.fleet import Vehicle
from app.models.inspection import CapturedImage, Finding, Review, TrainPass, VehiclePass
from app.models.organisation import AppUser, Division, MvisSite, Zone

__all__ = [
    "AppUser",
    "CapturedImage",
    "Division",
    "Finding",
    "MvisSite",
    "Review",
    "TrainPass",
    "Vehicle",
    "VehiclePass",
    "Zone",
]
