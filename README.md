# RailSight 🚆

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE) [![CI](https://github.com/CodeNerd-Utkarsh/railsight/actions/workflows/ci.yml/badge.svg)](https://github.com/CodeNerd-Utkarsh/railsight/actions/workflows/ci.yml)

**AI visual rail inspection platform for Indian Railways / DFCCIL.** It ingests images of the running gear and underframe of moving trains from wayside MVIS stations, runs AI inspection coach by coach and wagon by wagon, and gives C&W engineers and TXRs a fast review UI with IR-aligned severity flags.

> **Status: Phase 0 (Foundations), mock mode.** No cameras or AI models yet. Simulated trains, synthetic images and fixture-based "AI" bring the system to life, through the **same code paths** the live system will use. Switching to live is configuration only.
> 📄 [Spec](docs/spec.md) · 🗺️ [Plan](docs/plan.md) · 🔬 [Research & vision](docs/project01.md) · 📋 [Board](https://github.com/users/CodeNerd-Utkarsh/projects/3)

## How it works

### 1 · System architecture

```mermaid
flowchart TB
    CAM["🛤️ <b>MVIS wayside site</b><br/>HD cameras + RFID reader<br/><i>mock mode: train simulator</i>"]

    subgraph API["⚙️ RailSight API · FastAPI"]
        direction LR
        ING["<b>Ingestion</b><br/>validate manifest<br/>identify vehicles · RFID → OCR → check digit<br/>issue upload URLs · verify SHA-256"]
        QRY["<b>Query & review APIs</b><br/>train passes · vehicles · images<br/>confirm · change · false positive · add missed"]
    end

    subgraph DATA["🗄️ Data layer"]
        direction LR
        S3[("<b>Object storage · S3</b><br/>raw images, write-once")]
        Q[["<b>Redis queue</b><br/>1 job per vehicle"]]
        PG[("<b>PostgreSQL</b><br/>passes · findings · reviews")]
    end

    subgraph WORKER["🧠 Inspection workers × N · ARQ"]
        direction LR
        PIPE["quality gate → inference → severity rules<br/>→ EN/HI description → vehicle & train roll-up"]
        PORTS["<b>Ports</b> · mock ⇄ live by config<br/>InferenceProvider · DescriptionProvider"]
        PIPE <--> PORTS
    end

    UI["🖥️ <b>Web UI · React</b><br/>rake strip by severity · image viewer with AI boxes · review actions"]
    ENG(["👷 TXR / SSE C&W<br/>next station & yard"])

    CAM -- "① manifest" --> ING
    ING -- "② presigned upload URLs" --> CAM
    CAM == "③ images, direct upload" ==> S3
    ING -- "④ enqueue after hash check" --> Q
    Q -- "⑤ job" --> PIPE
    S3 -. "read images" .-> PIPE
    PIPE -- "⑥ findings + severities" --> PG
    PG <--> QRY
    QRY <-- "⑦ poll · review" --> UI
    S3 -. "presigned GET" .-> UI
    ENG --> UI
```

**Why this shape**
- **Images bypass the API.** Sites upload straight to object storage with presigned URLs, so a 600-axle rake (745 images) doesn't pass through API memory. The API only issues keys and checks hashes, and storage is write-once.
- **One queue job per vehicle.** The worker scales horizontally and retries are safe: re-running a job updates the AI findings and keeps human reviews.
- **Ports & adapters.** Cameras, AI models and IR systems (FOIS, NTES, CRIS) sit behind interfaces. Mock mode and live mode run the *same* code; only `RAILSIGHT_<PORT>=mock|live` changes.

### 2 · Life of one train pass

```mermaid
sequenceDiagram
    autonumber
    participant Site as MVIS site / simulator
    participant API as RailSight API
    participant S3 as Object storage
    participant DB as PostgreSQL
    participant Q as Redis queue
    participant W as Inspection worker
    participant UI as Web UI
    actor Eng as SSE / TXR

    Site->>API: POST /ingest/train-passes (manifest.v1)
    API->>API: validate schema, identify vehicles (RFID → OCR → check digit)
    API->>DB: train pass + vehicle passes + image rows (status: receiving)
    API-->>Site: presigned PUT URL per image
    par every image
        Site->>S3: PUT image bytes
    end
    Site->>API: POST …/complete
    API->>S3: verify SHA-256 of each image
    API->>DB: status: queued
    API->>Q: one job per vehicle
    loop each vehicle (parallel workers)
        Q->>W: inspect_vehicle_pass
        W->>S3: read images
        W->>W: inference → severity rules → EN/HI description
        W->>DB: findings, vehicle severity, then train roll-up (row lock)
    end
    UI->>API: poll GET /train-passes/{id}
    API-->>UI: rake strip: 4 Critical banner, 3 · 2 · 1 · 0
    Eng->>UI: open vehicle, inspect AI boxes on the image
    Eng->>API: POST /findings/{id}/reviews (confirm / change / false positive)
    API->>DB: append review, recompute vehicle + train severity
    API-->>UI: updated severities
```

### 3 · How severity is decided

```mermaid
flowchart TD
    IMG["Each camera view"] --> UP{"Uploaded and<br/>SHA-256 OK?"}
    UP -- no --> NI["View: Not inspected"]
    UP -- yes --> QG{"Image quality OK?<br/>(wet lens, mud, glare)"}
    QG -- no --> NI
    QG -- yes --> AI["AI findings → rules table<br/>component × defect → severity"]
    AI --> HUM{"Reviewed by a human?"}
    HUM -- yes --> FINAL["Final severity = latest review"]
    HUM -- no --> AISEV["Final severity = AI severity"]
    FINAL --> VEH
    AISEV --> VEH
    NI --> VEH["Vehicle roll-up"]
    VEH --> R1["max of findings"]
    R1 --> R2{"Any view not inspected<br/>and max below 3?"}
    R2 -- yes --> V0["⬜ 0 · Not inspected<br/>(never shown as Fine)"]
    R2 -- no --> V["Vehicle severity"]
    V0 --> TR["Train = max of vehicles<br/>(same not-inspected rule)"]
    V --> TR
```

| Level | Meaning | Action |
|---|---|---|
| 🟥 **4** | Critical | Attend before the train runs on |
| 🟧 **3** | Inspect at next station | Examine at the next C&W point |
| 🟨 **2** | Maintenance needed | Next scheduled maintenance |
| 🟩 **1** | Fine & operational | — |
| ⬜ **0** | Not inspected | Check manually (missing / unusable image) |

### 4 · Train pass status

```mermaid
stateDiagram-v2
    [*] --> receiving: manifest registered
    receiving --> queued: /complete (hashes verified)
    queued --> inspecting: first vehicle inspected
    inspecting --> complete: every vehicle inspected
    complete --> complete: reviews update severities
```

## Repository layout

```
apps/web     React + TypeScript + Vite + Tailwind + TanStack Query   → :5173
apps/api     Python FastAPI + SQLAlchemy 2 + Alembic                  → :8000  (/docs for OpenAPI)
             + ARQ inspection worker (app/worker.py)
packages/contracts   Versioned JSON Schemas (manifest.v1, fixture.v1, inference-result.v1) + openapi.json
packages/mock-data   Synthetic rakes (LHB, BOXNHL, 600-axle long haul) — fictional numbers, valid IR formats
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

## License

RailSight is open source under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE). Contributions are welcome: open an issue or a pull request (one branch per issue, conventional commits, CI green; see [`docs/plan.md`](docs/plan.md) §5–6).

## Disclaimer

Decision-support software. All data in mock mode is synthetic. People, vehicles and train passes are fictional. Not affiliated with or endorsed by Indian Railways, RDSO or DFCCIL.
