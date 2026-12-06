"""Review actions (#10): FR-REV-01…03, plus FR-INS-06 interplay."""

import pytest
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import AppUser, Review, TrainPass, VehiclePass
from app.models.enums import UserRole
from tests.pngs import finding, fixture, png
from tests.test_inspection import CLEAN, ingest, run_all


@pytest.fixture
async def user():
    async with SessionLocal() as s:
        u = AppUser(
            full_name="Ravi Kumar",
            email="sse@mock.test",
            designation="SSE/C&W",
            role=UserRole.sse_cw,
        )
        s.add(u)
        await s.commit()
        return u


@pytest.fixture
async def train(client, site, fake_store):
    """Vehicle 1 fine, vehicle 2 with a critical (left) and a maintenance finding (right)."""
    crit = png(fixture(finding("brake_block", "missing", 4)))
    worn = png(fixture(finding("damper", "oil_leak", 2)))
    ids = await ingest(
        client,
        fake_store,
        site,
        [{"SIDE_L_B1": CLEAN, "SIDE_R_B1": CLEAN}, {"SIDE_L_B1": crit, "SIDE_R_B1": worn}],
    )
    await run_all(ids, fake_store)
    return ids


async def detail(client, vp_id):
    return (await client.get(f"/api/v1/vehicle-passes/{vp_id}")).json()


def hdr(user):
    return {"X-User-Id": str(user.id)}


async def test_review_requires_a_user(client, train):
    f = (await detail(client, train[1]))["findings"][0]
    r = await client.post(f"/api/v1/findings/{f['id']}/reviews", json={"verdict": "confirmed"})
    assert r.status_code == 401


async def test_false_positive_lowers_vehicle_and_train(client, train, user, fake_store):
    d = await detail(client, train[1])
    crit = next(f for f in d["findings"] if f["severity"] == 4)
    url = f"/api/v1/findings/{crit['id']}/reviews"

    r = await client.post(url, json={"verdict": "false_positive"}, headers=hdr(user))
    assert r.status_code == 422  # remarks required

    r = await client.post(
        url,
        json={"verdict": "false_positive", "remarks": "shadow, block present"},
        headers=hdr(user),
    )
    assert r.status_code == 201, r.text
    assert r.json() == {
        "finding_id": crit["id"],
        "final_severity": 1,
        "vehicle_severity": 2,  # the damper leak remains
        "vehicle_review_status": "in_review",
        "train_severity": 2,
    }
    d = await detail(client, train[1])
    rev = next(f for f in d["findings"] if f["id"] == crit["id"])["reviews"]
    assert rev[0]["reviewer_name"] == "Ravi Kumar" and rev[0]["old_severity"] == 4
    assert d["vehicle"]["summary_en"].startswith("Damper")  # false positive no longer headlines

    # Re-running the pipeline keeps the human decision (FR-INS-06).
    await run_all(train, fake_store)
    d = await detail(client, train[1])
    again = next(f for f in d["findings"] if f["id"] == crit["id"])
    assert again["severity"] == 1 and again["ai_severity"] == 4 and d["vehicle"]["severity"] == 2


async def test_change_severity_then_confirm_is_append_only(client, train, user):
    d = await detail(client, train[1])
    leak = next(f for f in d["findings"] if f["severity"] == 2)
    crit = next(f for f in d["findings"] if f["severity"] == 4)
    url = f"/api/v1/findings/{leak['id']}/reviews"
    bad = await client.post(url, json={"verdict": "severity_changed"}, headers=hdr(user))
    assert bad.status_code == 422
    r = await client.post(
        url, json={"verdict": "severity_changed", "new_severity": 3}, headers=hdr(user)
    )
    assert r.json()["final_severity"] == 3 and r.json()["vehicle_severity"] == 4
    await client.post(url, json={"verdict": "confirmed"}, headers=hdr(user))
    r = await client.post(
        f"/api/v1/findings/{crit['id']}/reviews", json={"verdict": "confirmed"}, headers=hdr(user)
    )
    assert r.json()["vehicle_review_status"] == "reviewed" and r.json()["train_severity"] == 4
    async with SessionLocal() as s:
        reviews = (await s.scalars(select(Review).order_by(Review.created_at))).all()
    assert [(x.verdict, x.old_severity, x.new_severity) for x in reviews] == [
        ("severity_changed", 2, 3),
        ("confirmed", 3, 3),
        ("confirmed", 4, 4),
    ]


async def test_add_missed_defect(client, train, user):
    d1 = await detail(client, train[0])
    d2 = await detail(client, train[1])
    body = {
        "image_id": d1["images"][0]["id"],
        "component": "underframe",
        "defect_type": "hanging_part",
        "severity": 3,
        "geometry": {"type": "bbox", "x": 0.2, "y": 0.6, "w": 0.1, "h": 0.1},
        "remarks": "Loose pipe clamp hanging",
    }
    wrong = {**body, "image_id": d2["images"][0]["id"]}
    r = await client.post(
        f"/api/v1/vehicle-passes/{train[0]}/findings", json=wrong, headers=hdr(user)
    )
    assert r.status_code == 422
    r = await client.post(
        f"/api/v1/vehicle-passes/{train[0]}/findings", json=body, headers=hdr(user)
    )
    assert r.status_code == 201, r.text
    assert r.json()["vehicle_severity"] == 3 and r.json()["vehicle_review_status"] == "reviewed"

    d1 = await detail(client, train[0])
    (f,) = d1["findings"]
    assert f["source"] == "human" and f["model_version"] == "human"
    assert f["description_en"].startswith("Underframe has a hanging part (left side, bogie 1)")
    assert f["description_hi"] and f["reviews"][0]["remarks"] == "Loose pipe clamp hanging"
    assert f["reviews"][0]["verdict"] == "added_missed"
    async with SessionLocal() as s:
        tp = await s.get(TrainPass, (await s.get(VehiclePass, train[0])).train_pass_id)
        assert tp.severity == 4


async def test_users_list(client, user):
    r = await client.get("/api/v1/users")
    assert [u["full_name"] for u in r.json()] == ["Ravi Kumar"]
