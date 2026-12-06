"""Indian Railways vehicle numbers.

Wagons (since the Railway Board circular of 4 July 2003) use 11 digits:
  1-2 wagon type · 3-4 owning railway · 5-6 year of manufacture · 7-10 serial · 11 check digit.
Check digit: S1 = sum of digits in even positions (2,4,6,8,10), S2 = sum of odd positions
(1,3,5,7,9); total = 3*S1 + S2; check = amount needed to reach the next multiple of 10
(0 if already a multiple). Worked example: 3110169521 → 5 (31101695215).

Coaches carry a 5-digit number (6 digits on newer LHB / some zones). They have no check digit,
so only the format is validated.
"""

import re
from dataclasses import dataclass
from enum import StrEnum


class NumberKind(StrEnum):
    wagon = "wagon"
    coach = "coach"
    unknown = "unknown"


@dataclass(frozen=True)
class ParsedNumber:
    raw: str
    normalised: str
    kind: NumberKind
    valid: bool
    reason: str | None = None
    wagon_type: str | None = None
    owner_code: str | None = None
    year: str | None = None
    serial: str | None = None


def normalise(text: str | None) -> str:
    """OCR/stencil text → digits only ("31 10 16 9521 5" → "31101695215")."""
    return re.sub(r"\D", "", text or "")


def wagon_check_digit(first_ten: str) -> int:
    if not re.fullmatch(r"\d{10}", first_ten):
        raise ValueError("need exactly 10 digits")
    d = [int(c) for c in first_ten]
    s1 = d[1] + d[3] + d[5] + d[7] + d[9]  # positions 2,4,6,8,10
    s2 = d[0] + d[2] + d[4] + d[6] + d[8]  # positions 1,3,5,7,9
    return (10 - (3 * s1 + s2) % 10) % 10


def make_wagon_number(wagon_type: int, owner: int, year: int, serial: int) -> str:
    if not (0 <= wagon_type <= 99 and 0 <= owner <= 99 and 0 <= year <= 99 and 1 <= serial <= 9999):
        raise ValueError("component out of range")
    first_ten = f"{wagon_type:02d}{owner:02d}{year:02d}{serial:04d}"
    return first_ten + str(wagon_check_digit(first_ten))


def parse_vehicle_number(text: str | None) -> ParsedNumber:
    raw = text or ""
    n = normalise(raw)
    if len(n) == 11:
        expected = wagon_check_digit(n[:10])
        ok = int(n[10]) == expected
        return ParsedNumber(
            raw,
            n,
            NumberKind.wagon,
            ok,
            None if ok else f"check digit {n[10]} ≠ expected {expected}",
            wagon_type=n[0:2],
            owner_code=n[2:4],
            year=n[4:6],
            serial=n[6:10],
        )
    if len(n) in (5, 6):
        return ParsedNumber(raw, n, NumberKind.coach, True, year=n[:2])
    return ParsedNumber(raw, n, NumberKind.unknown, False, f"unrecognised length {len(n)}")
