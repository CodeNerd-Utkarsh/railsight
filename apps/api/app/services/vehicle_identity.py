"""Resolve which Vehicle a vehicle pass belongs to (FR-VEH-01, FR-VEH-02).

Order of trust: RFID (AIDC tag) → OCR/stencil number → claimed number in the manifest.
Invalid numbers (bad check digit, unknown format) are flagged and never linked.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.vehicle_numbers import parse_vehicle_number
from app.models import Vehicle


async def resolve_vehicle(session: AsyncSession, entry: dict) -> tuple[str | None, dict]:
    id_source = entry.get("id_source") or {}
    rfid = id_source.get("rfid_epc")
    ocr = id_source.get("ocr_text")
    claimed = entry.get("vehicle_no")

    by_rfid = None
    if rfid:
        by_rfid = await session.scalar(select(Vehicle).where(Vehicle.rfid_epc == rfid))

    number_text = ocr or claimed
    parsed = parse_vehicle_number(number_text) if number_text else None
    by_number = None
    if parsed and parsed.valid:
        by_number = await session.get(Vehicle, parsed.normalised)

    resolved = by_rfid or by_number
    info = {
        "claimed_vehicle_no": claimed,
        "type_code": entry.get("type_code"),
        "stock_type": entry.get("stock_type"),
        "rfid_epc": rfid,
        "ocr_text": ocr,
        "ocr_confidence": id_source.get("ocr_confidence"),
        "number_kind": parsed.kind if parsed else None,
        "number_valid": parsed.valid if parsed else None,
        "number_invalid_reason": parsed.reason if parsed else None,
        "rfid_matched": by_rfid is not None,
        "number_matched": by_number is not None,
        "sources_agree": (
            None if not (by_rfid and by_number) else by_rfid.vehicle_no == by_number.vehicle_no
        ),
        "resolved_by": "rfid" if by_rfid else ("number" if by_number else None),
        "id_invalid": bool(parsed and not parsed.valid),
    }
    return (resolved.vehicle_no if resolved else None), info
