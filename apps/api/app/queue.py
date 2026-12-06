"""Job queue (Redis + ARQ). Infrastructure, real in every environment; swappable for SQS/Kafka
behind this small interface."""

from functools import lru_cache
from typing import Protocol

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings

from app.core.config import get_settings

INSPECT_VEHICLE_PASS = "inspect_vehicle_pass"


class JobQueue(Protocol):
    async def enqueue_inspection(self, vehicle_pass_id: str) -> None: ...


class ArqJobQueue:
    def __init__(self, redis_url: str) -> None:
        self._settings = RedisSettings.from_dsn(redis_url)
        self._pool: ArqRedis | None = None

    async def _get_pool(self) -> ArqRedis:
        if self._pool is None:
            self._pool = await create_pool(self._settings)
        return self._pool

    async def enqueue_inspection(self, vehicle_pass_id: str) -> None:
        pool = await self._get_pool()
        # _job_id makes enqueueing idempotent: a re-sent /complete does not duplicate jobs.
        await pool.enqueue_job(
            INSPECT_VEHICLE_PASS, vehicle_pass_id, _job_id=f"inspect:{vehicle_pass_id}"
        )


@lru_cache
def get_job_queue() -> JobQueue:
    return ArqJobQueue(get_settings().redis_url)
