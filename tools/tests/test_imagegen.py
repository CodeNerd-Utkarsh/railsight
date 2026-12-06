import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from railsight_tools.imagegen.catalog import ALL_VIEWS, DEFECTS
from railsight_tools.imagegen.render import read_fixture, render_view

SCHEMA = json.loads(
    (
        Path(__file__).resolve().parents[2] / "packages/contracts/schemas/fixture.v1.schema.json"
    ).read_text()
)
VALIDATOR = Draft202012Validator(SCHEMA)


def test_render_is_deterministic():
    a = render_view("LHB", "SIDE_L_B1", ["spring_broken"], seed=42, label="235416")
    b = render_view("LHB", "SIDE_L_B1", ["spring_broken"], seed=42, label="235416")
    assert a.png == b.png


def test_fixture_is_embedded_and_matches_contract():
    r = render_view("WAGON", "SIDE_R_B2", ["brake_block_missing"], seed=1)
    fx = read_fixture(r.png)
    assert fx == r.fixture
    VALIDATOR.validate(fx)


@pytest.mark.parametrize("key", sorted(DEFECTS))
def test_each_defect_yields_one_finding_with_valid_bbox(key):
    spec = DEFECTS[key]
    stock = spec.stock[0]
    r = render_view(stock, spec.views[0], [key], seed=5)
    assert len(r.findings) == 1
    f = r.findings[0]
    assert (f["component"], f["defect_type"], f["severity"]) == (
        spec.component,
        spec.defect_type,
        spec.severity,
    )
    g = f["geometry"]
    assert 0 <= g["x"] and 0 <= g["y"] and g["x"] + g["w"] <= 1.0001 and g["y"] + g["h"] <= 1.0001
    VALIDATOR.validate(r.fixture)


@pytest.mark.parametrize("view", ALL_VIEWS)
def test_clean_views_have_no_findings(view):
    for stock in ("LHB", "WAGON", "LOCO"):
        r = render_view(stock, view, [], seed=9)
        assert r.findings == [] and r.fixture["quality_ok"] is True


@pytest.mark.parametrize("condition", ["wet_lens", "mud"])
def test_unusable_image_reports_quality_failure_not_fine(condition):
    r = render_view("WAGON", "SIDE_L_B1", ["brake_block_missing"], condition=condition, seed=3)
    assert r.fixture["quality_ok"] is False
    assert r.fixture["findings"] == []  # hidden defect → not inspected, never "fine"
    assert r.fixture["quality"] < 0.5


def test_unknown_defect_rejected():
    with pytest.raises(ValueError):
        render_view("LHB", "SIDE_L_B1", ["teleporting_bogie"])
