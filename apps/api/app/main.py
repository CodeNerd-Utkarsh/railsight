from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import catalog, ingest, reviews, system, train_passes, vehicle_passes
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="RailSight API",
        version=__version__,
        description="AI visual rail inspection platform for Indian Railways (mock-first).",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list(),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(system.router, prefix="/api/v1")
    app.include_router(catalog.router, prefix="/api/v1")
    app.include_router(ingest.router, prefix="/api/v1")
    app.include_router(train_passes.router, prefix="/api/v1")
    app.include_router(vehicle_passes.router, prefix="/api/v1")
    app.include_router(reviews.router, prefix="/api/v1")
    return app


app = create_app()
