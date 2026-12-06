"""Defect catalogue for synthetic images (subset of docs/project01.md §5).

`severity` is the ground-truth severity the fixture declares. The live rules engine (#6)
derives severity from component × defect, and both must agree for these classes.
"""

from dataclasses import dataclass

SIDE_VIEWS = ("SIDE_L_B1", "SIDE_L_B2", "SIDE_R_B1", "SIDE_R_B2")
UNDER_VIEWS = ("UNDER_LS",)
ALL_VIEWS = SIDE_VIEWS + UNDER_VIEWS


@dataclass(frozen=True)
class DefectSpec:
    key: str
    component: str
    defect_type: str
    severity: int
    views: tuple[str, ...]
    stock: tuple[str, ...]  # stock types where it can occur
    label_en: str


DEFECTS: dict[str, DefectSpec] = {
    d.key: d
    for d in [
        DefectSpec(
            "brake_block_missing",
            "brake_block",
            "missing",
            4,
            SIDE_VIEWS,
            ("WAGON", "LOCO"),
            "Brake block missing",
        ),
        DefectSpec(
            "brake_pad_missing",
            "brake_pad",
            "missing",
            4,
            SIDE_VIEWS,
            ("LHB",),
            "Disc brake pad missing",
        ),
        DefectSpec(
            "spring_broken",
            "spring",
            "broken",
            4,
            SIDE_VIEWS,
            ("LHB", "WAGON", "LOCO"),
            "Primary spring broken",
        ),
        DefectSpec(
            "hanging_part",
            "underframe",
            "hanging_part",
            3,
            ALL_VIEWS,
            ("LHB", "WAGON", "LOCO"),
            "Hanging part below underframe",
        ),
        DefectSpec(
            "wheel_flat",
            "wheel",
            "flat",
            3,
            SIDE_VIEWS,
            ("LHB", "WAGON", "LOCO"),
            "Wheel flat on tread",
        ),
        DefectSpec(
            "axle_box_bolts_missing",
            "axle_box",
            "cover_bolts_missing",
            3,
            SIDE_VIEWS,
            ("LHB", "WAGON", "LOCO"),
            "Axle box cover bolts missing",
        ),
        DefectSpec(
            "foreign_object",
            "bogie",
            "foreign_object",
            3,
            UNDER_VIEWS,
            ("LHB", "WAGON", "LOCO"),
            "Foreign object caught in under-gear",
        ),
        DefectSpec(
            "brake_block_worn",
            "brake_block",
            "worn_below_limit",
            2,
            SIDE_VIEWS,
            ("WAGON",),
            "Brake block worn",
        ),
        DefectSpec(
            "damper_oil_leak", "damper", "oil_leak", 2, SIDE_VIEWS, ("LHB",), "Damper oil leak"
        ),
        DefectSpec(
            "equipment_box_open",
            "equipment_box",
            "cover_open",
            2,
            UNDER_VIEWS,
            ("LHB",),
            "Under-slung equipment box cover open",
        ),
    ]
}

CONDITIONS = ("clear", "wet_lens", "mud")


def defects_for(stock_type: str, view: str) -> list[DefectSpec]:
    return [d for d in DEFECTS.values() if stock_type in d.stock and view in d.views]
