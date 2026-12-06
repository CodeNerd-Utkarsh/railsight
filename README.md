# RailSight 🚆

**AI visual rail inspection platform for Indian Railways / DFCCIL.** It ingests images of the running gear and underframe of moving trains from wayside MVIS stations, runs AI inspection coach by coach and wagon by wagon, and gives C&W engineers and TXRs a fast review UI with IR-aligned severity flags.

> **Status: Phase 0 (Foundations), mock mode.** No cameras or AI models yet. Simulated trains, synthetic images and fixture-based "AI" bring the system to life, through the **same code paths** the live system will use. Switching to live is configuration only.
> Full spec: [`docs/project01.md`](docs/project01.md) · Board: [GitHub Project](https://github.com/users/CodeNerd-Utkarsh/projects/3)

## Architecture (Phase 0)

```
apps/web     React + TypeScript + Vite + Tailwind + TanStack Query   → :5173
apps/api     Python FastAPI + SQLAlchemy 2 + Alembic                  → :8000  (/docs for OpenAPI)
packages/contracts   Versioned JSON Schemas (MVIS manifest v1, …)
infra/       Local infra config (SeaweedFS S3 identities)
docker-compose.yml   PostgreSQL 16 · Redis 7 · SeaweedFS (S3 API :8333) · Mailpit (:8025)
```

Every external dependency sits behind a **port** with a **mock** and a **live** adapter (`apps/api/app/ports`):
`inference` · `description` (VLM text) · `consist` (FOIS/ICMS) · `train_running` (NTES) · `notifier` · `maintenance_sink` (CRIS).
Choose per port with `RAILSIGHT_<PORT>=mock|live`. Every record carries `data_origin`, and the UI shows a **MOCK DATA** banner.

## Quick start

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/), Node 22+, pnpm.

```bash
cp .env.example .env
make up          # Postgres, Redis, SeaweedFS (S3), Mailpit
make install     # API + web dependencies
make migrate     # create schema
make seed        # mock master data: zones, divisions, MVIS sites, users (fictional)
make api         # http://localhost:8000/docs
make web         # http://localhost:5173
```

`make test` · `make lint` · `make help`

## Roadmap

See [`docs/project01.md` §14](docs/project01.md). Next up: ingestion API + signed uploads, synthetic image generator, train simulator (LHB rake / BOXNHL rake), fixture inference pipeline, and the vehicle inspection viewer.

## Disclaimer

Decision-support software. All data in mock mode is synthetic. People, vehicles and train passes are fictional. Not affiliated with or endorsed by Indian Railways, RDSO or DFCCIL.
