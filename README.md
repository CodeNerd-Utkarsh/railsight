# RailSight 🚆

**AI visual rail inspection platform for Indian Railways / DFCCIL.** It ingests images of the running gear and underframe of moving trains from wayside MVIS stations, runs AI inspection coach by coach and wagon by wagon, and gives C&W engineers and TXRs a fast review UI with IR-aligned severity flags.

> **Status: Phase 0 (Foundations), mock mode.** No cameras or AI models yet. Simulated trains, synthetic images and fixture-based "AI" bring the system to life, through the **same code paths** the live system will use. Switching to live is configuration only.
> 📄 [Spec](docs/spec.md) · 🗺️ [Plan](docs/plan.md) · 🔬 [Research & vision](docs/project01.md) · 📋 [Board](https://github.com/users/CodeNerd-Utkarsh/projects/3)

## Architecture (Phase 0)

```
apps/web     React + TypeScript + Vite + Tailwind + TanStack Query   → :5173
apps/api     Python FastAPI + SQLAlchemy 2 + Alembic                  → :8000  (/docs for OpenAPI)
packages/contracts   Versioned JSON Schemas (manifest.v1, fixture.v1)
packages/mock-data   Synthetic rakes (LHB, BOXNHL) — fictional numbers, valid IR formats
tools/               Synthetic image generator + MVIS train simulator (mock mode)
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
make worker      # inspection worker: mock AI findings + severity roll-up
make web         # http://localhost:5173
make simulate    # send a mock LHB rake through the ingestion API (RAKE=boxnhl for freight)
make load        # 600-axle rake through API + worker, checked against ground truth
make e2e         # Playwright happy path: simulate → review → severities update
```

`make test` · `make lint` · `make help`

## Roadmap

See [`docs/plan.md`](docs/plan.md). **M0 Skeleton ✅ · M1 First simulated train ✅**. **M2 · Findings & review loop ✅ (Phase 0 exit)**. Next: **M3 · Operational workflow** (login + RBAC, critical alerts, review queue, live updates, Hindi/PWA, audit log).

## Disclaimer

Decision-support software. All data in mock mode is synthetic. People, vehicles and train passes are fictional. Not affiliated with or endorsed by Indian Railways, RDSO or DFCCIL.
