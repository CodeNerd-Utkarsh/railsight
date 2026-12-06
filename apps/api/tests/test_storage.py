import hashlib

import httpx
import pytest
from moto import mock_aws

from app.core.config import Settings
from app.storage import ObjectAlreadyExists, RawImageStore, raw_image_key


@pytest.fixture
def store():
    with mock_aws():
        s = RawImageStore(Settings(s3_endpoint_url=None))  # moto intercepts real AWS endpoint
        s._s3.create_bucket(
            Bucket=s.bucket, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"}
        )
        yield s


def put(store: RawImageStore, key: str, data: bytes) -> None:
    store._s3.put_object(Bucket=store.bucket, Key=key, Body=data)


async def test_presign_put_refuses_existing_key(store):
    put(store, "raw/a.png", b"x")
    with pytest.raises(ObjectAlreadyExists):
        await store.presign_put("raw/a.png")


async def test_presign_put_for_new_key(store):
    url = await store.presign_put("raw/new.png")
    assert "raw/new.png" in url and "X-Amz-Signature" in url


async def test_verify_sha256(store):
    data = b"fake image bytes"
    put(store, "raw/b.png", data)
    good = await store.verify_sha256("raw/b.png", hashlib.sha256(data).hexdigest())
    bad = await store.verify_sha256("raw/b.png", "0" * 64)
    missing = await store.verify_sha256("raw/none.png", "0" * 64)
    assert good.exists and good.sha256_ok and good.size == len(data)
    assert bad.exists and not bad.sha256_ok
    assert not missing.exists and not missing.sha256_ok


def test_raw_image_key_layout():
    key = raw_image_key("MVIS-NR-DLI-01", "2026-12-06T09:15:42+05:30", "TP-1", 3, "v/SIDE_L.png")
    assert key == "raw/MVIS-NR-DLI-01/2026/12/06/TP-1/003/v_SIDE_L.png"


def test_uri_roundtrip():
    s = RawImageStore(Settings())
    assert s.key_from_uri(s.uri("raw/x.png")) == "raw/x.png"


@pytest.mark.integration
async def test_presigned_upload_against_local_s3():
    """Runs against docker-compose SeaweedFS (skipped when unreachable)."""
    s = RawImageStore(Settings())
    try:
        await s.ensure_bucket()
    except Exception:
        pytest.skip("local S3 not running")
    import uuid

    key = f"test/{uuid.uuid4()}.png"
    data = b"\x89PNG integration"
    url = await s.presign_put(key)
    r = httpx.put(url, content=data, headers={"Content-Type": "image/png"})
    assert r.status_code == 200, r.text
    assert (await s.verify_sha256(key, hashlib.sha256(data).hexdigest())).sha256_ok
    with pytest.raises(ObjectAlreadyExists):
        await s.presign_put(key)
