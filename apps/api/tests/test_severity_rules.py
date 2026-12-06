import importlib.util
from pathlib import Path

import pytest

from app.domain.severity import RULES, rule_severity, train_severity, vehicle_severity
from app.ports import DetectedFinding
from app.ports.adapters.mock import TemplateDescription
from app.ports.adapters.png_text import NotAPng, png_text_chunks
from tests.pngs import finding, fixture, png

CATALOG = Path(__file__).resolve().parents[3] / "tools/railsight_tools/imagegen/catalog.py"


def test_rules_agree_with_synthetic_defect_catalogue():
    spec = importlib.util.spec_from_file_location("catalog", CATALOG)
    catalog = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(catalog)
    for d in catalog.DEFECTS.values():
        assert RULES[(d.component, d.defect_type)] == d.severity, d.key


def test_unknown_defect_is_never_fine():
    assert rule_severity("pantograph", "odd", model_severity=1) == 2
    assert rule_severity("pantograph", "odd", model_severity=9) == 4
    assert rule_severity("brake_block", "missing", model_severity=2) == 4  # rule wins


@pytest.mark.parametrize(
    "findings, all_views, expected",
    [
        ([], True, 1),
        ([2, 3], True, 3),
        ([], False, 0),  # NFR-05: a missing view is never Fine
        ([2], False, 0),
        ([3], False, 3),
        ([4], False, 4),  # a critical is always shown
    ],
)
def test_vehicle_rollup(findings, all_views, expected):
    assert vehicle_severity(findings, all_views) == expected


@pytest.mark.parametrize(
    "vehicles, expected",
    [([1, 1, 2], 2), ([1, 0, 2], 0), ([0, 4, 1], 4), ([1, 3, 0], 3), ([], 0)],
)
def test_train_rollup(vehicles, expected):
    assert train_severity(vehicles) == expected


def test_png_text_reader_handles_text_and_ztxt():
    fx = fixture(finding("spring", "broken", 4))
    for compressed in (False, True):
        chunks = png_text_chunks(png(fx, compressed=compressed))
        assert '"spring"' in chunks["railsight:fixture"]
    assert png_text_chunks(png(None)) == {}
    with pytest.raises(NotAPng):
        png_text_chunks(b"GIF89a")


async def test_template_description_en_hi():
    det = DetectedFinding("brake_block", "missing", {}, 0.9, 4)
    text = await TemplateDescription().describe(det, {"view": "left", "bogie": 2, "severity": 4})
    assert (
        text["en"]
        == "Brake block missing (left side, bogie 2). CRITICAL: attend before the train runs on."
    )
    assert "ब्रेक ब्लॉक गायब है" in text["hi"] and "बोगी 2" in text["hi"]
