from app.db.session import SessionLocal
from app.models import VehiclePass
from tests.pngs import finding, fixture, png
from tests.test_inspection import CLEAN, ingest, run_all


async def test_detail_shows_rake_strip_in_position_order(client, site, fake_store):
    crit = png(fixture(finding("spring", "broken", 4)))
    wet = png(fixture(quality_ok=False))
    ids = await ingest(
        client,
        fake_store,
        site,
        [
            {"SIDE_L_B1": CLEAN, "SIDE_R_B1": CLEAN},
            {"SIDE_L_B1": crit, "SIDE_R_B1": CLEAN},
            {"SIDE_L_B1": wet, "SIDE_R_B1": CLEAN},
        ],
    )
    async with SessionLocal() as s:
        tp_id = (await s.get(VehiclePass, ids[0])).train_pass_id

    before = (await client.get(f"/api/v1/train-passes/{tp_id}")).json()
    assert before["status"] == "queued" and before["vehicles_inspected"] == 0
    assert [v["severity"] for v in before["vehicles"]] == [0, 0, 0]

    await run_all(ids, fake_store)
    r = await client.get(f"/api/v1/train-passes/{tp_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "complete" and body["severity"] == 4
    assert body["station_code"] == "DLI" and body["vehicles_inspected"] == 3
    assert [v["position"] for v in body["vehicles"]] == [1, 2, 3]
    assert [v["severity"] for v in body["vehicles"]] == [1, 4, 0]
    assert body["severity_counts"] == {"0": 1, "1": 1, "2": 0, "3": 0, "4": 1}
    v2 = body["vehicles"][1]
    assert v2["findings"] == 1 and v2["images"] == 2 and v2["coverage_pct"] == 100.0
    assert v2["summary_en"].startswith("Primary spring broken") and v2["summary_hi"]
    assert body["vehicles"][0]["id_flag"] == "unidentified"  # no number, no RFID in manifest


async def test_detail_404(client, site):
    r = await client.get("/api/v1/train-passes/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
