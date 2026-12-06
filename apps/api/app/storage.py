"""Raw image storage over the S3 API (SeaweedFS locally, AWS S3 / S3-compatible in prod).

Not a mocked port: the same code runs in every environment (docs/project01.md §1.1).
Integrity rules (FR-ING-04, FR-ING-06, NFR-04):
  * keys are assigned by the server, never by the uploader;
  * an upload URL is only issued for a key that does not exist yet (write-once);
  * an object is accepted only if its streamed SHA-256 equals the manifest's declaration.
In production the bucket additionally has S3 Object Lock enabled.
"""

import asyncio
import hashlib
from dataclasses import dataclass
from functools import lru_cache

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import Settings, get_settings


class ObjectAlreadyExists(Exception):
    """Raised when an upload URL is requested for a key that already holds data."""


@dataclass(frozen=True)
class VerifyResult:
    exists: bool
    sha256_ok: bool
    size: int | None = None
    actual_sha256: str | None = None


class RawImageStore:
    def __init__(self, settings: Settings) -> None:
        self.bucket = settings.s3_bucket_raw
        self.ttl = settings.presign_ttl_seconds
        common = dict(
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        self._s3 = boto3.client("s3", endpoint_url=settings.s3_endpoint_url, **common)
        public = settings.s3_public_endpoint_url or settings.s3_endpoint_url
        self._s3_public = boto3.client("s3", endpoint_url=public, **common)

    # ---- helpers -------------------------------------------------------------------------
    def uri(self, key: str) -> str:
        return f"s3://{self.bucket}/{key}"

    def key_from_uri(self, uri: str) -> str:
        prefix = f"s3://{self.bucket}/"
        if not uri.startswith(prefix):
            raise ValueError(f"URI {uri!r} is not in bucket {self.bucket!r}")
        return uri[len(prefix) :]

    def _exists_sync(self, key: str) -> int | None:
        try:
            return self._s3.head_object(Bucket=self.bucket, Key=key)["ContentLength"]
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}:
                return None
            raise

    # ---- API -----------------------------------------------------------------------------
    async def exists(self, key: str) -> bool:
        return await asyncio.to_thread(self._exists_sync, key) is not None

    async def presign_put(self, key: str, content_type: str = "image/png") -> str:
        if await self.exists(key):
            raise ObjectAlreadyExists(key)
        return await asyncio.to_thread(
            self._s3_public.generate_presigned_url,
            "put_object",
            Params={"Bucket": self.bucket, "Key": key, "ContentType": content_type},
            ExpiresIn=self.ttl,
        )

    async def presign_get(self, key: str) -> str:
        return await asyncio.to_thread(
            self._s3_public.generate_presigned_url,
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=self.ttl,
        )

    def _verify_sync(self, key: str, expected_sha256: str) -> VerifyResult:
        size = self._exists_sync(key)
        if size is None:
            return VerifyResult(exists=False, sha256_ok=False)
        body = self._s3.get_object(Bucket=self.bucket, Key=key)["Body"]
        digest = hashlib.sha256()
        for chunk in iter(lambda: body.read(1024 * 1024), b""):
            digest.update(chunk)
        actual = digest.hexdigest()
        return VerifyResult(
            exists=True,
            sha256_ok=actual == expected_sha256.lower(),
            size=size,
            actual_sha256=actual,
        )

    async def verify_sha256(self, key: str, expected_sha256: str) -> VerifyResult:
        return await asyncio.to_thread(self._verify_sync, key, expected_sha256)

    async def read(self, key: str) -> bytes:
        def _read() -> bytes:
            return self._s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()

        return await asyncio.to_thread(_read)

    async def ensure_bucket(self) -> None:
        def _ensure() -> None:
            try:
                self._s3.head_bucket(Bucket=self.bucket)
            except ClientError:
                self._s3.create_bucket(
                    Bucket=self.bucket,
                    CreateBucketConfiguration={"LocationConstraint": self._s3.meta.region_name},
                )

        await asyncio.to_thread(_ensure)


def raw_image_key(
    site_id: str, captured_at_iso: str, train_pass_ref: str, position: int, file_name: str
) -> str:
    """Server-assigned key: raw/<site>/<yyyy>/<mm>/<dd>/<pass>/<pos>/<file>."""
    day = captured_at_iso[:10]  # YYYY-MM-DD
    yyyy, mm, dd = day.split("-")
    safe = file_name.replace("/", "_").replace("\\", "_")
    return f"raw/{site_id}/{yyyy}/{mm}/{dd}/{train_pass_ref}/{position:03d}/{safe}"


@lru_cache
def get_raw_store() -> RawImageStore:
    return RawImageStore(get_settings())
