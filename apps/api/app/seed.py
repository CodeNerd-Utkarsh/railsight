"""Seed mock MASTER data only (zones, divisions, MVIS sites, users).

Train passes are never seeded directly — they must arrive through the ingestion API via the
train simulator, so mock data exercises the same path as live data (docs/project01.md §1.1).
All people below are fictional.
"""

import asyncio

from sqlalchemy.dialects.postgresql import insert

from app.db.session import SessionLocal
from app.models import AppUser, Division, MvisSite, Zone
from app.models.enums import UserRole

ZONES = [
    ("NR", "Northern Railway"),
    ("NFR", "Northeast Frontier Railway"),
    ("SECR", "South East Central Railway"),
    ("DFCCIL", "Dedicated Freight Corridor Corporation of India Ltd"),
]
DIVISIONS = [
    ("DLI", "Delhi", "NR"),
    ("LMG", "Lumding", "NFR"),
    ("BSP", "Bilaspur", "SECR"),
    ("WDFC", "Western DFC", "DFCCIL"),
]
SITES = [
    dict(
        id="MVIS-NR-DLI-01",
        station_code="DLI",
        station_name="Delhi Jn (simulated)",
        division_code="DLI",
        section="DLI–PNP",
        km_post="12/4",
    ),
    dict(
        id="MVIS-NFR-LMG-01",
        station_code="LMG",
        station_name="Lumding Jn (simulated)",
        division_code="LMG",
        section="LMG–GHY",
        km_post="180/2",
    ),
    dict(
        id="MVIS-DFC-W-01",
        station_code="NRKR",
        station_name="New Rewari (simulated)",
        division_code="WDFC",
        section="Rewari–Phulera",
        km_post="35/1",
    ),
]
USERS = [
    dict(
        full_name="Asha Verma",
        email="txr.dli@mock.railsight.local",
        designation="TXR",
        role=UserRole.txr,
        zone_code="NR",
        division_code="DLI",
        depot="DLI C&W",
    ),
    dict(
        full_name="Ravi Kumar",
        email="sse.cw.dli@mock.railsight.local",
        designation="SSE/C&W",
        role=UserRole.sse_cw,
        zone_code="NR",
        division_code="DLI",
        depot="DLI Coaching Depot",
    ),
    dict(
        full_name="Meera Das",
        email="control.lmg@mock.railsight.local",
        designation="Mechanical Controller",
        role=UserRole.mech_control,
        zone_code="NFR",
        division_code="LMG",
    ),
    dict(
        full_name="Admin",
        email="admin@mock.railsight.local",
        designation="System Admin",
        role=UserRole.admin,
    ),
]


async def seed() -> None:
    async with SessionLocal() as s:
        for code, name in ZONES:
            await s.execute(insert(Zone).values(code=code, name=name).on_conflict_do_nothing())
        for code, name, zone in DIVISIONS:
            await s.execute(
                insert(Division)
                .values(code=code, name=name, zone_code=zone)
                .on_conflict_do_nothing()
            )
        for site in SITES:
            await s.execute(
                insert(MvisSite)
                .values(
                    **site, rig_config={"cameras": 7}, health_status="simulated", data_origin="mock"
                )
                .on_conflict_do_nothing()
            )
        for u in USERS:
            await s.execute(
                insert(AppUser).values(**u, data_origin="mock").on_conflict_do_nothing()
            )
        await s.commit()
    print(
        f"Seeded {len(ZONES)} zones, {len(DIVISIONS)} divisions, {len(SITES)} MVIS sites, {len(USERS)} users"
    )


if __name__ == "__main__":
    asyncio.run(seed())
