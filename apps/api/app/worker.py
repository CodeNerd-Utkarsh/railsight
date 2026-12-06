"""Inspection worker (ARQ). Run: `make worker` (= `uv run arq app.worker.WorkerSettings`).

One job per vehicle pass, enqueued by POST /ingest/train-passes/{id}/complete. The adapters
come from configuration (RAILSIGHT_INFERENCE / RAILSIGHT_DESCRIPTION = mock|live); this module
has no mock-specific code.
"""

import logging
import uuid
from dataclasses import asdict

from arq import Retry, func
from arq.connections import RedisSettings

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.ports.registry import get_adapter
from app.queue import INSPECT_VEHICLE_PASS
from app.services.inspection import VehiclePassNotFound, inspect_vehicle_pass

log = logging.getLogger("railsight.worker")
MAX_TRIES = 5


async def run_inspection(ctx: dict, vehicle_pass_id: str) -> dict:
    try:
        async with SessionLocal() as session:
            outcome = await inspect_vehicle_pass(
                session,
                uuid.UUID(vehicle_pass_id),
                get_adapter("inference"),
                get_adapter("description"),
            )
    except VehiclePassNotFound:
        log.error("vehicle pass %s not found; dropping job", vehicle_pass_id)
        return {"vehicle_pass_id": vehicle_pass_id, "error": "not found"}
    except Exception as exc:
        # Storage/DB hiccups are transient: retry with backoff. The job is idempotent.
        tries = ctx.get("job_try", 1)
        if tries < MAX_TRIES:
            log.warning(
                "inspection of %s failed (try %s): %r; retrying", vehicle_pass_id, tries, exc
            )
            raise Retry(defer=2 * tries) from exc
        raise
    log.info(
        "inspected %s: severity=%s coverage=%s%% findings=%s train=%s/%s",
        vehicle_pass_id,
        outcome.severity,
        outcome.coverage_pct,
        outcome.findings,
        outcome.train_status,
        outcome.train_severity,
    )
    return asdict(outcome)


class WorkerSettings:
    functions = [func(run_inspection, name=INSPECT_VEHICLE_PASS, max_tries=MAX_TRIES)]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 16
    job_timeout = 120
    keep_result = 3600
