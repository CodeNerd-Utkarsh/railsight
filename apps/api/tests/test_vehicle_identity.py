from app.db.session import SessionLocal
from app.models import Vehicle
from app.models.enums import StockType
from app.services.vehicle_identity import resolve_vehicle


async def _vehicles():
    async with SessionLocal() as s:
        s.add_all(
            [
                Vehicle(vehicle_no="31101695215", stock_type=StockType.wagon, rfid_epc="EPC-A"),
                Vehicle(vehicle_no="235416", stock_type=StockType.lhb, rfid_epc="EPC-B"),
            ]
        )
        await s.commit()


async def test_resolves_by_rfid_first():
    await _vehicles()
    async with SessionLocal() as s:
        no, info = await resolve_vehicle(s, {"id_source": {"rfid_epc": "EPC-A"}})
    assert no == "31101695215" and info["resolved_by"] == "rfid"


async def test_resolves_by_ocr_when_no_rfid():
    await _vehicles()
    async with SessionLocal() as s:
        no, info = await resolve_vehicle(s, {"id_source": {"ocr_text": "3110 1695 215"}})
    assert no == "31101695215" and info["resolved_by"] == "number"


async def test_invalid_check_digit_is_flagged_and_not_linked():
    await _vehicles()
    async with SessionLocal() as s:
        no, info = await resolve_vehicle(s, {"vehicle_no": "31101695214"})
    assert no is None and info["id_invalid"] is True


async def test_disagreeing_sources_are_reported():
    await _vehicles()
    async with SessionLocal() as s:
        no, info = await resolve_vehicle(
            s, {"id_source": {"rfid_epc": "EPC-A", "ocr_text": "235416"}}
        )
    assert no == "31101695215"  # RFID wins
    assert info["sources_agree"] is False


async def test_unknown_vehicle_left_unlinked():
    await _vehicles()
    async with SessionLocal() as s:
        no, info = await resolve_vehicle(s, {"vehicle_no": "999999"})
    assert no is None and info["id_invalid"] is False and info["resolved_by"] is None
