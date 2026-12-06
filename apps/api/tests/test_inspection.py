"""Inspection pipeline (#6): FR-INS-01…06, NFR-05 invariants."""

import hashlib
import uuid

import pytest
from sqlalchemy import select

from app.contracts import validation_errors
from app.db.session import SessionLocal
from app.models import AppUser, Finding, Review, TrainPass, VehiclePass
from app.models.enums import ReviewVerdict, UserRole
from app.ports import InferenceResult
from app.ports.adapters.mock import FixtureInference, TemplateDescription
from app.services.inspection import inspect_vehicle_pass
from tests.pngs import finding, fixture, png

CAMS = [("SIDE_L_B1", "left", 1), ("SIDE_R_B1", "right", 1)]


def manifest_for(site: str, vehicles: list[dict[str, bytes]], ref: str = "TP-INSPECT-1") -> dict:
    consist = []
    for pos, images in enumerate(vehicles, start=1):
        consist.append(
            {
                "position": pos,
                "stock_type": "WAGON",
                "images": [
                    {
                        "camera": cam,
                        "view": view,
                        "bogie": bogie,
                        "file_name": f"{cam}.png",
                        "sha256": hashlib.sha256(images[cam]).hexdigest(),
                    }
                    for cam, view, bogie in CAMS
                ],
            }
        )
    return {
        "schema_version": "1",
        "site_id": site,
        "train_pass_id": ref,
        "captured_at": "2026-12-06T09:15:42+05:30",
        "axle_count": 4 * len(vehicles),
        "data_origin": "mock",
        "consist": consist,
    }


async def ingest(client, fake_store, site, vehicles, skip_upload=()) -> list[uuid.UUID]:
    """Register + upload + complete; returns vehicle pass ids in position order."""
    m = manifest_for(site, vehicles)
    reg = (await client.post("/api/v1/ingest/train-passes", json=m)).json()
    for slot in reg["uploads"]:
        cam = slot["file_name"].removesuffix(".png")
        if (slot["position"], cam) not in skip_upload:
            fake_store.upload(slot["url"], vehicles[slot["position"] - 1][cam])
    r = await client.post(f"/api/v1/ingest/train-passes/{reg['train_pass_id']}/complete")
    assert r.status_code == 202
    async with SessionLocal() as s:
        rows = await s.scalars(
            select(VehiclePass)
            .where(VehiclePass.train_pass_id == uuid.UUID(reg["train_pass_id"]))
            .order_by(VehiclePass.position)
        )
        return [vp.id for vp in rows]


async def run_all(ids, fake_store, inference=None):
    inference = inference or FixtureInference(store=fake_store)
    outcomes = []
    for vid in ids:
        async with SessionLocal() as s:
            outcomes.append(await inspect_vehicle_pass(s, vid, inference, TemplateDescription()))
    return outcomes


CLEAN = png(fixture())


async def test_critical_defect_flows_to_vehicle_and_train(client, site, fake_store):
    crit = png(fixture(finding("brake_block", "missing", 4)))
    ids = await ingest(
        client,
        fake_store,
        site,
        [{"SIDE_L_B1": CLEAN, "SIDE_R_B1": CLEAN}, {"SIDE_L_B1": crit, "SIDE_R_B1": CLEAN}],
    )
    first, second = await run_all(ids, fake_store)
    assert first.severity == 1 and first.coverage_pct == 100.0 and first.findings == 0
    assert first.train_status == "inspecting"
    assert second.severity == 4 and second.train_status == "complete" and second.train_severity == 4

    async with SessionLocal() as s:
        f = (await s.scalars(select(Finding))).one()
        assert f.model_version == "mock-fixture-v1" and f.source == "ai"
        assert f.ai_severity == 4 and f.geometry["type"] == "bbox" and f.confidence == 0.93
        assert f.description_en.startswith("Brake block missing (left side, bogie 1)")
        assert "ब्रेक ब्लॉक" in f.description_hi
        vp = await s.get(VehiclePass, ids[1])
        assert vp.inspected_at is not None and vp.summary_en.startswith("Brake block missing")
        tp = await s.get(TrainPass, vp.train_pass_id)
        assert tp.status == "complete" and tp.severity == 4


async def test_bad_view_is_never_fine(client, site, fake_store):
    """NFR-05 / FR-INS-03: wet lens on one view → vehicle Not inspected, not Fine."""
    wet = png(fixture(finding("wheel", "flat", 3), quality_ok=False))
    ids = await ingest(client, fake_store, site, [{"SIDE_L_B1": CLEAN, "SIDE_R_B1": wet}])
    (out,) = await run_all(ids, fake_store)
    assert out.severity == 0 and out.coverage_pct == 50.0
    assert out.findings == 0  # findings on a failed-quality image are ignored
    assert out.train_severity == 0 and out.train_status == "complete"


async def test_missing_upload_with_serious_finding_elsewhere(client, site, fake_store):
    flat = png(fixture(finding("wheel", "flat", 3)))
    ids = await ingest(
        client,
        fake_store,
        site,
        [{"SIDE_L_B1": flat, "SIDE_R_B1": CLEAN}],
        skip_upload={(1, "SIDE_R_B1")},
    )
    (out,) = await run_all(ids, fake_store)
    assert out.severity == 3 and out.views_inspected == 1 and out.views_expected == 2


async def test_image_without_ground_truth_is_not_inspected(client, site, fake_store):
    ids = await ingest(client, fake_store, site, [{"SIDE_L_B1": png(None), "SIDE_R_B1": b"x"}])
    (out,) = await run_all(ids, fake_store)
    assert out.severity == 0 and out.views_inspected == 0
    async with SessionLocal() as s:
        vp = await s.get(VehiclePass, ids[0])
        assert vp.summary_en == "Not inspected: no usable images."


class Scripted:
    """Stand-in model whose output a test can change between runs."""

    model_version = "scripted-v1"

    def __init__(self, findings=(), bad=False):
        self.findings, self.bad = list(findings), bad

    async def inspect_image(self, uri, ctx):
        if ctx["camera"] != "SIDE_L_B1":
            return InferenceResult(self.model_version)
        if self.bad:
            return InferenceResult("", quality_ok=True)  # breaks the contract (empty version)
        return InferenceResult(self.model_version, self.findings)


async def test_contract_breaking_result_makes_view_not_inspected(client, site, fake_store):
    ids = await ingest(client, fake_store, site, [{"SIDE_L_B1": CLEAN, "SIDE_R_B1": CLEAN}])
    (out,) = await run_all(ids, fake_store, Scripted(bad=True))
    assert out.severity == 0 and out.views_inspected == 1


async def test_rerun_is_idempotent_and_keeps_human_work(client, site, fake_store):
    """FR-INS-06."""
    from app.ports import DetectedFinding

    geom = {"type": "bbox", "x": 0.1, "y": 0.1, "w": 0.1, "h": 0.1}
    spring = DetectedFinding("spring", "broken", geom, 0.9, 4)
    worn = DetectedFinding("brake_block", "worn_below_limit", geom, 0.8, 2)
    ids = await ingest(client, fake_store, site, [{"SIDE_L_B1": CLEAN, "SIDE_R_B1": CLEAN}])
    model = Scripted([spring, worn])
    await run_all(ids, fake_store, model)
    await run_all(ids, fake_store, model)  # retry: no duplicates

    async with SessionLocal() as s:
        found = {f.defect_type: f for f in await s.scalars(select(Finding))}
        assert set(found) == {"broken", "worn_below_limit"}
        user = AppUser(
            full_name="Test SSE", email="sse@example.test", designation="SSE", role=UserRole.sse_cw
        )
        s.add(user)
        await s.flush()
        s.add(
            Review(
                finding_id=found["broken"].id, reviewer_id=user.id, verdict=ReviewVerdict.confirmed
            )
        )
        s.add(
            Finding(
                vehicle_pass_id=ids[0],
                component="underframe",
                defect_type="hanging_part",
                ai_severity=3,
                model_version="human",
                source="human",
            )
        )
        await s.commit()
        spring_id = found["broken"].id

    # The model no longer reports anything: the unreviewed AI finding goes, the reviewed one
    # and the human-added one stay, and the vehicle still shows the critical.
    (out,) = await run_all(ids, fake_store, Scripted([]))
    async with SessionLocal() as s:
        left = {(f.source, f.defect_type): f.id for f in await s.scalars(select(Finding))}
    assert left == {
        ("ai", "broken"): spring_id,
        ("human", "hanging_part"): left[("human", "hanging_part")],
    }
    assert out.severity == 4


def test_fixture_inference_output_matches_contract():
    fx = fixture(finding("spring", "broken", 4))
    doc = {
        "model_version": FixtureInference.model_version,
        "quality_ok": True,
        "findings": fx["findings"],
    }
    assert validation_errors("inference-result.v1", doc) == []


@pytest.mark.parametrize("missing", ["model_version", "findings"])
def test_contract_rejects_incomplete_result(missing):
    doc = {"model_version": "m", "quality_ok": True, "findings": []}
    del doc[missing]
    assert validation_errors("inference-result.v1", doc)
