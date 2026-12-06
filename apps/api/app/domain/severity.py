"""Severity rules and roll-ups (FR-INS-04, NFR-05). Pure functions, no I/O.

Rules map (component, defect_type) to a severity. Phase 2 (FR-INS-08) moves this table into
configurable data. Until then it lives here, and it must agree with the synthetic defect
catalogue in tools/railsight_tools/imagegen/catalog.py (a test checks this).
"""

from collections.abc import Iterable

from app.models.enums import Severity

S = Severity

# component × defect_type → severity. Matches docs/project01.md §5 (defect catalogue).
RULES: dict[tuple[str, str], Severity] = {
    ("brake_block", "missing"): S.critical,
    ("brake_pad", "missing"): S.critical,
    ("spring", "broken"): S.critical,
    ("wheel", "crack"): S.critical,
    ("coupler", "knuckle_pin_missing"): S.critical,
    ("underframe", "hanging_part"): S.inspect_next_station,
    ("wheel", "flat"): S.inspect_next_station,
    ("axle_box", "cover_bolts_missing"): S.inspect_next_station,
    ("bogie", "foreign_object"): S.inspect_next_station,
    ("wheel", "thin_flange"): S.inspect_next_station,
    ("brake_block", "worn_below_limit"): S.maintenance,
    ("damper", "oil_leak"): S.maintenance,
    ("equipment_box", "cover_open"): S.maintenance,
}


def rule_severity(component: str, defect_type: str, model_severity: int) -> int:
    """Severity from the rules table. A pair the table does not know keeps the model's
    severity, but never below Maintenance: a reported defect is never 'Fine'."""
    rule = RULES.get((component, defect_type))
    if rule is not None:
        return int(rule)
    return max(int(S.maintenance), min(int(model_severity), int(S.critical)))


def vehicle_severity(finding_severities: Iterable[int], all_views_inspected: bool) -> int:
    """vehicle = max(findings); 0 (Not inspected) if a view is missing and nothing is ≥ 3."""
    top = max(finding_severities, default=int(S.fine))
    if not all_views_inspected and top < S.inspect_next_station:
        return int(S.not_inspected)
    return int(top)


def train_severity(vehicle_severities: Iterable[int]) -> int:
    """train = max(vehicles), with the same safety rule: if any vehicle is Not inspected and
    nothing is ≥ 3, the train is Not inspected rather than Fine/Maintenance (NFR-05)."""
    sev = list(vehicle_severities)
    if not sev:
        return int(S.not_inspected)
    top = max(sev)
    if S.not_inspected in sev and top < S.inspect_next_station:
        return int(S.not_inspected)
    return int(top)
