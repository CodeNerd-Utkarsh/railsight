from uuid import UUID

from fastapi import APIRouter, Body, Depends, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.queue import JobQueue, get_job_queue
from app.services.ingestion import IngestionError, complete_train_pass, register_train_pass
from app.storage import RawImageStore, get_raw_store

router = APIRouter(prefix="/ingest", tags=["ingest"])


class UploadSlotOut(BaseModel):
    image_id: UUID
    position: int
    file_name: str
    content_type: str
    url: str


class RegisterOut(BaseModel):
    train_pass_id: UUID
    external_ref: str
    status: str
    created: bool
    uploads: list[UploadSlotOut]


class CompleteOut(BaseModel):
    train_pass_id: UUID
    status: str
    images_verified: int
    images_failed: int
    images_missing: int
    jobs_enqueued: int


def _error(e: IngestionError) -> JSONResponse:
    return JSONResponse(
        status_code=e.status_code, content={"detail": e.message, "errors": e.errors}
    )


@router.post(
    "/train-passes",
    response_model=RegisterOut,
    status_code=201,
    responses={200: {"description": "Already registered (idempotent re-send)"}},
)
async def register(
    response: Response,
    manifest: dict = Body(..., description="MVIS manifest, see manifest.v1.schema.json"),
    session: AsyncSession = Depends(get_session),
    store: RawImageStore = Depends(get_raw_store),
):
    try:
        res = await register_train_pass(session, store, manifest)
    except IngestionError as e:
        return _error(e)
    if not res.created:
        response.status_code = 200
    return RegisterOut(
        train_pass_id=res.train_pass.id,
        external_ref=res.train_pass.external_ref,
        status=res.train_pass.status,
        created=res.created,
        uploads=[UploadSlotOut(**s.__dict__) for s in res.uploads],
    )


@router.post("/train-passes/{train_pass_id}/complete", response_model=CompleteOut, status_code=202)
async def complete(
    train_pass_id: UUID,
    session: AsyncSession = Depends(get_session),
    store: RawImageStore = Depends(get_raw_store),
    queue: JobQueue = Depends(get_job_queue),
):
    try:
        res = await complete_train_pass(session, store, queue, train_pass_id)
    except IngestionError as e:
        return _error(e)
    return CompleteOut(
        train_pass_id=res.train_pass.id,
        status=res.train_pass.status,
        images_verified=res.images_verified,
        images_failed=res.images_failed,
        images_missing=res.images_missing,
        jobs_enqueued=res.jobs_enqueued,
    )
