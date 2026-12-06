import json

import pytest

from app.domain.vehicle_numbers import (
    NumberKind,
    make_wagon_number,
    normalise,
    parse_vehicle_number,
    wagon_check_digit,
)
from app.seed import RAKES_DIR


def test_published_worked_example():
    # Wikipedia "Wagon numbering system in India": 3110169521 → check digit 5
    assert wagon_check_digit("3110169521") == 5
    assert parse_vehicle_number("31101695215").valid


def test_check_digit_zero_when_total_is_multiple_of_ten():
    # 3*S1 + S2 = 3*(0+0+0+0+0) + (1+0+0+0+9) = 10 → 0
    assert wagon_check_digit("1000000090") == 0


def test_wrong_check_digit_is_invalid_with_reason():
    p = parse_vehicle_number("31101695214")
    assert p.kind == NumberKind.wagon and not p.valid and "expected 5" in p.reason


def test_ocr_noise_is_normalised():
    assert normalise(" 31 10 16-9521 5 ") == "31101695215"
    assert parse_vehicle_number("31 10 16 9521 5").valid


def test_fields_decoded():
    p = parse_vehicle_number("31101695215")
    assert (p.wagon_type, p.owner_code, p.year, p.serial) == ("31", "10", "16", "9521")


def test_make_wagon_number_roundtrip():
    no = make_wagon_number(10, 3, 22, 4567)
    assert len(no) == 11 and parse_vehicle_number(no).valid


@pytest.mark.parametrize(
    "text,kind,valid",
    [
        ("235416", NumberKind.coach, True),
        ("30251", NumberKind.coach, True),
        ("1234", NumberKind.unknown, False),
        ("", NumberKind.unknown, False),
    ],
)
def test_coach_and_unknown_formats(text, kind, valid):
    p = parse_vehicle_number(text)
    assert p.kind == kind and p.valid is valid


def test_all_mock_rake_numbers_are_valid_and_unique():
    numbers = []
    for path in RAKES_DIR.glob("*.json"):
        for v in json.loads(path.read_text())["stock"]:
            assert parse_vehicle_number(v["vehicle_no"]).valid, v
            numbers.append(v["vehicle_no"])
    assert len(numbers) == len(set(numbers)) == 23 + 59 + 149  # LHB, BOXNHL, 600-axle
