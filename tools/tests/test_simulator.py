import hashlib
import json
from datetime import datetime

from jsonschema import Draft202012Validator, FormatChecker

from railsight_tools.imagegen.render import read_fixture
from railsight_tools.simulator.scenario import REPO_ROOT, build_pass, load_rake, plan_train

MANIFEST = Draft202012Validator(
    json.loads((REPO_ROOT / "packages/contracts/schemas/manifest.v1.schema.json").read_text()),
    format_checker=FormatChecker(),
)
WHEN = datetime.fromisoformat("2026-12-06T09:15:42+05:30")


def test_manifest_matches_contract_and_hashes():
    sim = build_pass("lhb", "MVIS-NR-DLI-01", seed=11, captured_at=WHEN)
    MANIFEST.validate(sim.manifest)
    m = sim.manifest
    assert len(m["consist"]) == 23 and m["axle_count"] == 6 + 22 * 4
    for v in m["consist"]:
        for img in v["images"]:
            data = sim.images[(v["position"], img["file_name"])]
            assert hashlib.sha256(data).hexdigest() == img["sha256"]


def test_boxnhl_manifest_is_valid():
    sim = build_pass("boxnhl", "MVIS-DFC-W-01", seed=3, captured_at=WHEN)
    MANIFEST.validate(sim.manifest)
    assert len(sim.manifest["consist"]) == 59 and len(sim.images) == 59 * 5


def test_same_seed_same_pass():
    a = build_pass("lhb", "MVIS-NR-DLI-01", seed=5, captured_at=WHEN)
    b = build_pass("lhb", "MVIS-NR-DLI-01", seed=5, captured_at=WHEN)
    assert a.manifest == b.manifest and a.images == b.images


def test_ensure_critical_puts_one_critical_on_a_non_loco():
    plans = plan_train(load_rake("lhb"), seed=1, defect_scale=0.0001, ensure_critical=True)
    crit = [p for p in plans if p.expected_severity == 4]
    assert len(crit) == 1 and crit[0].stock_type != "LOCO"


def test_images_carry_ground_truth_matching_plan():
    sim = build_pass("boxnhl", "MVIS-DFC-W-01", seed=8, captured_at=WHEN, defect_scale=5)
    planned = {(p.position, cam): v for p in sim.plans for cam, v in p.views.items()}
    for (pos, file_name), png in sim.images.items():
        cam = file_name.split("_", 1)[1].removesuffix(".png")
        view = planned[(pos, cam)]
        fx = read_fixture(png)
        if view.condition == "clear":
            assert len(fx["findings"]) == len(view.defects)
        else:
            assert fx["quality_ok"] is False and fx["findings"] == []


def test_severity_mix_is_mostly_fine():
    plans = plan_train(load_rake("boxnhl"), seed=99, ensure_critical=False)
    fine = sum(p.expected_severity == 1 for p in plans)
    assert fine / len(plans) > 0.6


INFERENCE = Draft202012Validator(
    json.loads(
        (REPO_ROOT / "packages/contracts/schemas/inference-result.v1.schema.json").read_text()
    )
)


def test_embedded_ground_truth_is_a_valid_inference_result():
    """FixtureInference turns the PNG chunk into inference-result.v1; it must validate."""
    sim = build_pass("lhb", "MVIS-NR-DLI-01", seed=4, captured_at=WHEN, defect_scale=10)
    n = 0
    for png in sim.images.values():
        fx = read_fixture(png)
        INFERENCE.validate(
            {
                "model_version": "mock-fixture-v1",
                "quality_ok": fx["quality_ok"],
                "findings": fx["findings"],
            }
        )
        n += len(fx["findings"])
    assert n > 0


def test_long_haul_rake_is_600_axles():
    rake = load_rake("boxnhl600")
    sim_axles = sum(6 if v["stock_type"] == "LOCO" else 4 for v in rake["stock"])
    assert sim_axles == 600 and len(rake["stock"]) == 149
    numbers = [v["vehicle_no"] for v in rake["stock"]]
    others = {v["vehicle_no"] for r in ("lhb", "boxnhl") for v in load_rake(r)["stock"]}
    assert len(set(numbers)) == 149 and not set(numbers) & others


def test_expected_train_severity_mirrors_api_rule():
    from railsight_tools.simulator.load import expected_train_severity

    assert expected_train_severity([1, 2, 1]) == 2
    assert expected_train_severity([1, 0, 2]) == 0
    assert expected_train_severity([0, 3]) == 3
