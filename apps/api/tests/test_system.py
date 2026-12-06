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


async def test_fixture_inference_returns_ground_truth():
    result = await mock.FixtureInference().inspect_image(
        "s3://raw/x.png",
        {
            "fixture": {
                "findings": [
                    {
                        "component": "brake_block",
                        "defect_type": "missing",
                        "geometry": {"type": "bbox", "x": 0.1, "y": 0.2, "w": 0.1, "h": 0.1},
                        "confidence": 0.98,
                        "severity": 4,
                    }
                ]
            }
        },
    )
    assert result.model_version == "mock-fixture-v1"
    assert result.findings[0].severity == 4


def test_models_create_on_sqlite():
    from sqlalchemy import create_engine

    import app.models  # noqa: F401
    from app.db.base import Base

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    assert {"train_pass", "vehicle_pass", "finding", "review", "mvis_site"} <= set(
        Base.metadata.tables
    )
