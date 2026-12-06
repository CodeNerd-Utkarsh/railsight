from app.core.config import AdapterMode, Settings
from app.ports.adapters import mock
from app.ports.registry import get_adapter


async def test_health_reports_database(client):
    r = await client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"


async def test_system_info_shows_mock_mode(client):
    r = await client.get("/api/v1/system/info")
    body = r.json()
    assert body["data_origin"] == "mock"
    assert set(body["adapters"]) == {
        "inference",
        "description",
        "consist",
        "train_running",
        "notifier",
        "maintenance_sink",
    }


def test_default_adapters_are_mock():
    assert all(m == AdapterMode.mock for m in Settings().adapter_modes().values())
    assert isinstance(get_adapter("inference"), mock.FixtureInference)


async def test_fixture_inference_reads_ground_truth_from_storage(fake_store):
    from tests.pngs import finding, fixture, png

    fake_store.objects["raw/x.png"] = png(fixture(finding("brake_block", "missing", 4)))
    result = await mock.FixtureInference(store=fake_store).inspect_image(
        "s3://railsight-raw/raw/x.png", {}
    )
    assert result.model_version == "mock-fixture-v1" and result.quality_ok
    assert result.findings[0].severity == 4
    assert result.findings[0].geometry["type"] == "bbox"


def test_models_create_on_sqlite():
    from sqlalchemy import create_engine

    import app.models  # noqa: F401
    from app.db.base import Base

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    assert {"train_pass", "vehicle_pass", "finding", "review", "mvis_site"} <= set(
        Base.metadata.tables
    )
