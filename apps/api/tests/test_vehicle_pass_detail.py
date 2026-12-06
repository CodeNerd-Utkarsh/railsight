from app.db.session import SessionLocal
from app.models import VehiclePass
from tests.pngs import finding, fixture, png
from tests.test_inspection import CLEAN, ingest, run_all


async def test_vehicle_detail_has_images_findings_and_neighbours(client, site, fake_store):
    crit = png(fixture(finding("brake_block", "missing", 4), finding("wheel", "flat", 3, x=0.7)))
    ids = await ingest(
        client,
        fake_store,
        site,
        [{"SIDE_L_B1": CLEAN, "SIDE_R_B1": CLEAN}, {"SIDE_L_B1": crit, "SIDE_R_B1": CLEAN}],
        skip_upload={(1, "SIDE_R_B1")},
    )
    await run_all(ids, fake_store)

    body = (await client.get(f"/api/v1/vehicle-passes/{ids[1]}")).json()
    assert body["vehicle"]["position"] == 2 and body["vehicle"]["severity"] == 4
    assert body["previous"]["id"] == str(ids[0]) and body["previous"]["severity"] == 0
    assert body["next"] is None
    assert body["station_code"] == "DLI" and body["model_version"] == "mock-fixture-v1"
    assert [i["camera_id"] for i in body["images"]] == ["SIDE_L_B1", "SIDE_R_B1"]
    assert all(i["url"].startswith("http://fake-s3/raw/") for i in body["images"])
    sev = [(f["defect_type"], f["severity"]) for f in body["findings"]]
    assert sev == [("missing", 4), ("flat", 3)]  # worst first
    left = next(i for i in body["images"] if i["camera_id"] == "SIDE_L_B1")
    assert all(f["image_id"] == left["id"] for f in body["findings"])
    assert (
        body["findings"][0]["geometry"]["type"] == "bbox" and body["findings"][0]["reviews"] == []
    )

    first = (await client.get(f"/api/v1/vehicle-passes/{ids[0]}")).json()
    missing = next(i for i in first["images"] if i["camera_id"] == "SIDE_R_B1")
    assert missing["url"] is None and missing["upload_status"] == "failed"
    assert missing["quality_ok"] is False
    async with SessionLocal() as s:
        assert (await s.get(VehiclePass, ids[0])).severity == 0


async def test_vehicle_detail_404(client, site):
    r = await client.get("/api/v1/vehicle-passes/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
