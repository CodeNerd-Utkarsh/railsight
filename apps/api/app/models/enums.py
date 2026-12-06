from enum import IntEnum, StrEnum


class Severity(IntEnum):
    """docs/project01.md §6 — 0 is 'not inspected', never treated as fine."""

    not_inspected = 0
    fine = 1
    maintenance = 2
    inspect_next_station = 3
    critical = 4


class StockType(StrEnum):
    icf = "ICF"
    lhb = "LHB"
    emu = "EMU"
    vande_bharat = "VB"
    wagon = "WAGON"
    loco = "LOCO"


class Direction(StrEnum):
    up = "UP"
    dn = "DN"


class ProcessingStatus(StrEnum):
    receiving = "receiving"
    queued = "queued"
    inspecting = "inspecting"
    complete = "complete"
    failed = "failed"


class ImageView(StrEnum):
    left = "left"
    right = "right"
    under = "under"
    oblique = "oblique"


class ReviewVerdict(StrEnum):
    confirmed = "confirmed"
    severity_changed = "severity_changed"
    false_positive = "false_positive"
    added_missed = "added_missed"


class ReviewStatus(StrEnum):
    pending = "pending"
    in_review = "in_review"
    reviewed = "reviewed"


class UserRole(StrEnum):
    txr = "TXR"
    sse_cw = "SSE_CW"
    mech_control = "MECH_CONTROL"
    sr_dme = "SR_DME"
    ml_reviewer = "ML_REVIEWER"
    admin = "ADMIN"


class UploadStatus(StrEnum):
    pending = "pending"
    verified = "verified"
    failed = "failed"
