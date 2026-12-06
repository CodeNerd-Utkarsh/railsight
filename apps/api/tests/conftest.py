"""Test setup: a dedicated Postgres database (railsight_test) + in-memory fakes for storage
and queue. Postgres comes from docker compose locally and a service container in CI."""

import hashlib
import os

os.environ["RAILSIGHT_ENV"] = "test"
os.environ.setdefault(
    "RAILSIGHT_DATABASE_URL",
    "postgresql+asyncpg://railsight:railsight@localhost:5432/railsight_test",
)

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

import app.models  # noqa: E402,F401
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Division, MvisSite, Zone  # noqa: E402
from app.queue import get_job_queue  # noqa: E402
from app.storage import VerifyResult, get_raw_store  # noqa: E402

DB_URL = os.environ["RAILSIGHT_DATABASE_URL"]


@pytest.fixture(scope="session", autouse=True)
def _database():
    import asyncio

    async def setup():
        dsn = DB_URL.replace("postgresql+asyncpg", "postgresql")
        base, name = dsn.rsplit("/", 1)
        conn = await asyncpg.connect(f"{base}/postgres")
        if not await conn.fetchval("SELECT 1 FROM pg_database WHERE datname=$1", name):
            await conn.execute(f'CREATE DATABASE "{name}"')
        await conn.close()
        engine = create_async_engine(DB_URL, poolclass=NullPool)
        async with engine.begin() as c:
            await c.run_sync(Base.metadata.drop_all)
            await c.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(setup())
    yield


@pytest.fixture(autouse=True)
async def _clean_tables():
    tables = ", ".join(t.name for t in reversed(Base.metadata.sorted_tables))
    async with SessionLocal() as s:
        await s.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        await s.commit()
    yield


@pytest.fixture
async def site():
    async with SessionLocal() as s:
        s.add(Zone(code="NR", name="Northern Railway"))
        await s.flush()
        s.add(Division(code="DLI", name="Delhi", zone_code="NR"))
        await s.flush()
        s.add(
            MvisSite(
                id="MVIS-NR-DLI-01",
                station_code="DLI",
                station_name="Delhi",
                division_code="DLI",
                rig_config={},
                data_origin="mock",
            )
        )
        await s.commit()
    return "MVIS-NR-DLI-01"


class FakeStore:
    """In-memory RawImageStore stand-in with the same write-once semantics."""

    bucket = "railsight-raw"

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def uri(self, key: str) -> str:
        return f"s3://{self.bucket}/{key}"

    def key_from_uri(self, uri: str) -> str:
        return uri.removeprefix(f"s3://{self.bucket}/")

    async def exists(self, key: str) -> bool:
        return key in self.objects

    async def presign_put(self, key: str, content_type: str = "image/png") -> str:
        from app.storage import ObjectAlreadyExists

        if key in self.objects:
            raise ObjectAlreadyExists(key)
        return f"http://fake-s3/{key}?sig=1"

    async def presign_get(self, key: str) -> str:
        return f"http://fake-s3/{key}?get=1"

    async def verify_sha256(self, key: str, expected: str) -> VerifyResult:
        if key not in self.objects:
            return VerifyResult(exists=False, sha256_ok=False)
        actual = hashlib.sha256(self.objects[key]).hexdigest()
        return VerifyResult(True, actual == expected, len(self.objects[key]), actual)

    async def read(self, key: str) -> bytes:
        return self.objects[key]

    def upload(self, url: str, data: bytes) -> None:
        self.objects[url.removeprefix("http://fake-s3/").split("?")[0]] = data


class FakeQueue:
    def __init__(self) -> None:
        self.jobs: list[str] = []

    async def enqueue_inspection(self, vehicle_pass_id: str) -> None:
        if vehicle_pass_id not in self.jobs:
            self.jobs.append(vehicle_pass_id)


@pytest.fixture
def fake_store():
    return FakeStore()


@pytest.fixture
def fake_queue():
    return FakeQueue()


@pytest.fixture
async def client(fake_store, fake_queue):
    app.dependency_overrides[get_raw_store] = lambda: fake_store
    app.dependency_overrides[get_job_queue] = lambda: fake_queue
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()
