import copy
import hashlib

IMG_A = b"image-a"
IMG_B = b"image-b"


def manifest(site_id: str, ref: str = "TP-20261206-091542-DLI-DN") -> dict:
    return {
        "schema_version": "1",
        "site_id": site_id,
        "line": "DN",
        "train_pass_id": ref,
        "train_no": "12301",
        "captured_at": "2026-12-06T09:15:42+05:30",
        "speed_kmph": 62.4,
        "axle_count": 8,
        "data_origin": "mock",
        "consist": [
            {
                "position": 1,
                "vehicle_no": "235416",
                "stock_type": "LHB",
                "images": [
                    {
                        "camera": "SIDE_L_B1",
                        "view": "left",
                        "bogie": 1,
                        "file_name": "a.png",
                        "sha256": hashlib.sha256(IMG_A).hexdigest(),
                    },
                    {
                        "camera": "UNDER_LS",
                        "view": "under",
                        "file_name": "b.png",
                        "sha256": hashlib.sha256(IMG_B).hexdigest(),
                    },
                ],
            },
            {
                "position": 2,
                "images": [
                    {
                        "camera": "SIDE_L_B1",
                        "view": "left",
                        "file_name": "a.png",
                        "sha256": hashlib.sha256(IMG_A).hexdigest(),
                    },
                ],
            },
        ],
    }


async def test_register_returns_upload_slots(client, site):
    r = await client.post("/api/v1/ingest/train-passes", json=manifest(site))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["created"] is True and body["status"] == "receiving"
    assert len(body["uploads"]) == 3
    assert all(
        u["url"].startswith("http://fake-s3/raw/MVIS-NR-DLI-01/2026/12/06/")
        for u in body["uploads"]
    )

    passes = (await client.get("/api/v1/train-passes")).json()
    assert passes[0]["vehicle_count"] == 2 and passes[0]["status"] == "receiving"


async def test_invalid_manifest_is_rejected_with_errors(client, site):
    bad = manifest(site)
    del bad["axle_count"]
    bad["consist"][0]["images"][0]["sha256"] = "not-a-hash"
    r = await client.post("/api/v1/ingest/train-passes", json=bad)
    assert r.status_code == 422
    messages = " ".join(e["message"] for e in r.json()["errors"])
    assert "axle_count" in messages and "does not match" in messages


async def test_duplicate_positions_rejected(client, site):
    bad = manifest(site)
    bad["consist"][1]["position"] = 1
    r = await client.post("/api/v1/ingest/train-passes", json=bad)
    assert r.status_code == 422


async def test_unknown_site_rejected(client, site):
    r = await client.post("/api/v1/ingest/train-passes", json=manifest("MVIS-XX-NOPE-01"))
    assert r.status_code == 422 and "unknown MVIS site" in r.json()["detail"]


async def test_live_manifest_refused_in_mock_environment(client, site):
    m = manifest(site)
    m["data_origin"] = "live"
    r = await client.post("/api/v1/ingest/train-passes", json=m)
    assert r.status_code == 409


async def test_register_is_idempotent(client, site, fake_store):
    first = (await client.post("/api/v1/ingest/train-passes", json=manifest(site))).json()
    fake_store.upload(first["uploads"][0]["url"], IMG_A)  # one image already uploaded
    again = await client.post("/api/v1/ingest/train-passes", json=copy.deepcopy(manifest(site)))
    assert again.status_code == 200
    body = again.json()
    assert body["created"] is False and body["train_pass_id"] == first["train_pass_id"]
    assert len(body["uploads"]) == 2  # only the images not yet uploaded


async def test_complete_verifies_checksums_and_enqueues(client, site, fake_store, fake_queue):
    reg = (await client.post("/api/v1/ingest/train-passes", json=manifest(site))).json()
    data = {"a.png": IMG_A, "b.png": IMG_B}
    up = reg["uploads"]
    fake_store.upload(up[0]["url"], data[up[0]["file_name"]])
    fake_store.upload(up[1]["url"], b"TAMPERED")  # wrong bytes
    # third image never uploaded

    r = await client.post(f"/api/v1/ingest/train-passes/{reg['train_pass_id']}/complete")
    assert r.status_code == 202, r.text
    body = r.json()
    assert body == {
        "train_pass_id": reg["train_pass_id"],
        "status": "queued",
        "images_verified": 1,
        "images_failed": 1,
        "images_missing": 1,
        "jobs_enqueued": 2,
    }
    assert len(fake_queue.jobs) == 2

    # Re-sending /complete is safe: no duplicate jobs, status unchanged.
    r2 = await client.post(f"/api/v1/ingest/train-passes/{reg['train_pass_id']}/complete")
    assert r2.json()["status"] == "queued" and len(fake_queue.jobs) == 2


async def test_complete_unknown_pass_404(client, site):
    r = await client.post(
        "/api/v1/ingest/train-passes/00000000-0000-0000-0000-000000000000/complete"
    )
    assert r.status_code == 404
