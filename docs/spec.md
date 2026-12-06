# RailSight — Product & Technical Specification

| | |
|---|---|
| **Version** | 0.1 (draft) · 2026-12-06 |
| **Status** | Phase 0 – Foundations (mock mode) |
| **Owner** | CodeNerd-Utkarsh |
| **Background & research** | [`project01.md`](project01.md) (IR context, global benchmarks, defect catalogue, severity model) |
| **Delivery plan** | [`plan.md`](plan.md) |

This document says **what** RailSight must do and **how we know it works**. Requirements have IDs (`FR-ING-01`) so issues, PRs and tests can refer to them.

---

## 1. Purpose

RailSight is the **server and UI** for a wayside AI visual inspection system for **Indian Railways (IR) and DFCCIL**. It receives images of the running gear and underframe of moving trains from MVIS sites, inspects every vehicle (coach, wagon, loco), groups the findings into **inspection bundles** with IR-aligned severity, alerts on critical defects, and lets C&W engineers **review, confirm or correct** each finding.

### 1.1 Goals
1. Every train passing an MVIS site gets a complete, recorded, per-vehicle inspection.
2. Critical defects reach Mechanical Control and the next C&W examination point **before the train gets there**.
3. Engineers review AI findings faster than a manual examination, and every review improves the system.
4. Runs end to end on **mock data today** and on **real data later through configuration only**.

### 1.2 Non-goals (for now)
- Building camera hardware, edge capture firmware or training production AI models.
- Making safety decisions automatically. RailSight is **decision support**, and an authorised IR official decides.
- Track or OHE inspection (rolling stock only).
- Real integrations with FOIS / ICMS / NTES / CRIS (stubs behind ports until access exists).

---

## 2. Constraints & assumptions

| ID | Constraint | Consequence |
|---|---|---|
| C-1 | No camera systems available | The **train simulator** is the only `CaptureSource` for now |
| C-2 | No LLM / vision model available | `InferenceProvider` = **fixture inference** (ground truth shipped with synthetic images). `DescriptionProvider` = **templates** (EN/HI) |
| C-3 | Dummy data and images bring the system to life | Synthetic image generator + seed master data. All people and vehicles are fictional |
| C-4 | The same build must run on real data | Ports & adapters chosen by config. No mock branches in domain code. Train passes enter **only** through the ingestion API |
| C-5 | Progress is tracked in the GitHub Project | Every requirement maps to issues on the [board](https://github.com/users/CodeNerd-Utkarsh/projects/3) |

---

## 3. Users & roles

| Role (IR designation) | Main jobs | Permissions (target) |
|---|---|---|
| **TXR** (Train Examiner) at a C&W point | Check findings for trains arriving at their point; do the physical check; record the outcome | Read trains for their division; review severity ≥ 3; attach a field photo |
| **SSE / JE (C&W)** – depot | Review all findings for the home fleet; raise and close maintenance entries | Review all severities for depot vehicles; maintenance entries |
| **Mechanical Controller** (division) | Watch the live board; acknowledge critical alerts; coordinate with the Section Controller | All trains in the division; acknowledge and escalate alerts |
| **Sr. DME / ADME (C&W)** | Oversight, analytics, escalations | Read-only across the division/zone; dashboards |
| **ML / quality reviewer** | Audit verdicts, curate data | Read all; label data |
| **Admin** | Sites, users, rules, adapters | Everything |

Phase 0 has no login (all endpoints open, local only). Write actions identify the reviewer with an `X-User-Id` header, a seeded mock user picked in the UI ("Acting as", from `GET /users`). Authentication and RBAC arrive in Phase 1 (`FR-ADM-02`, #14) and replace that header.

---

## 4. Domain glossary (short)

| Term | Meaning |
|---|---|
| **MVIS site** | Wayside camera station (real or simulated), identified as `MVIS-<ZONE>-<STN>-<NN>` |
| **Train pass** | One train passing one site at one time |
| **Vehicle pass / inspection bundle** | One vehicle within a train pass: its images, findings and severity |
| **Finding** | One detected (or human-added) defect: component, defect type, geometry, confidence, severity |
| **Review** | A human verdict on a finding |
| **Severity** | 0 Not inspected · 1 Fine · 2 Maintenance · 3 Inspect at next station · 4 Critical ([project01.md §6](project01.md)) |
| **Data origin** | `mock` or `live`, stamped on every record |

Full IR glossary: [project01.md §16](project01.md).

---

## 5. Functional requirements

Priority: **M** = must (MVP), **S** = should, **C** = could. Phase = the delivery phase in [`plan.md`](plan.md).

### 5.1 Ingestion (`ING`)

| ID | Requirement | Pri | Phase |
|---|---|---|---|
| FR-ING-01 | Accept a **train-pass manifest** (`packages/contracts/schemas/manifest.v1.schema.json`) at `POST /api/v1/ingest/train-passes`. Reject invalid manifests with 422 and a list of schema errors | M | 0 |
| FR-ING-02 | On a valid manifest, create `TrainPass`, `VehiclePass` and `CapturedImage` rows (status `receiving`) and return one **presigned upload URL per image** | M | 0 |
| FR-ING-03 | Ingestion is **idempotent** by `train_pass_id` (external ref): re-sending the same manifest returns the existing pass and fresh URLs for images not yet uploaded | M | 0 |
| FR-ING-04 | `POST /api/v1/ingest/train-passes/{id}/complete` checks every image exists in storage with the declared **SHA-256**. On mismatch or missing object, the image is marked failed and its views count as *Not inspected* | M | 0 |
| FR-ING-05 | After completion, enqueue **one inspection job per vehicle pass** and set the train pass to `queued` | M | 0 |
| FR-ING-06 | Raw images are **write-once**: the API never overwrites or deletes a raw object | M | 0 |
| FR-ING-07 | Record site rig health from the manifest (`rig_health`) and show sites with degraded rigs | S | 1 |

**Acceptance criteria (Phase 0)**
```gherkin
Scenario: Simulator sends a valid LHB rake
  Given the MVIS site "MVIS-NR-DLI-01" exists
  When the simulator posts a manifest with 22 vehicles and 154 images
  Then the API responds 201 with 154 presigned upload URLs
  And after uploading and calling /complete, 22 inspection jobs are queued

Scenario: Tampered image
  Given an image was uploaded whose SHA-256 differs from the manifest
  When /complete is called
  Then that image is marked "failed" and the affected view is "Not inspected"
  And it is never reported as "Fine"
```

### 5.2 Vehicle identification (`VEH`)

| ID | Requirement | Pri | Phase |
|---|---|---|---|
| FR-VEH-01 | Validate **11-digit IR wagon numbers**, including the check digit. Invalid numbers are flagged `id_invalid` and are not linked to a vehicle master | M | 0 |
| FR-VEH-02 | Link a vehicle pass to the `Vehicle` master by RFID EPC first, then OCR text, and record which sources agreed (`id_sources`) | M | 0 |
| FR-VEH-03 | Compare the detected consist with the planned consist (`ConsistProvider`) and set `consist_match` = `match` / `mismatch` / `unknown` | S | 1 |
| FR-VEH-04 | Vehicle history: list every pass of a vehicle with its severity and findings | M | 1 |

### 5.3 Inspection pipeline (`INS`)

| ID | Requirement | Pri | Phase |
|---|---|---|---|
| FR-INS-01 | A worker processes each vehicle job by running the configured `InferenceProvider` on each image, then `DescriptionProvider` (EN + HI) for each finding | M | 0 |
| FR-INS-02 | Each finding stores component, defect type, **normalised geometry** (0–1 bbox/polygon), confidence, AI severity and **model version** (`mock-fixture-v1` in mock mode) | M | 0 |
| FR-INS-03 | An image failing the quality gate makes its view *Not inspected* (severity 0) for that vehicle | M | 0 |
| FR-INS-04 | Severity roll-up: **vehicle = max(findings)**, but 0 if any expected view is missing and no finding is ≥ 3. **Train = max(vehicles)**. A severity 4 anywhere is always shown | M | 0 |
| FR-INS-05 | Coverage % per vehicle = inspected views / expected views for its stock type | S | 0 |
| FR-INS-06 | The pipeline is retry-safe: re-running a job replaces that job's AI findings and **keeps human reviews and added findings** | M | 0 |
| FR-INS-07 | Comparison with the previous pass: mark findings as `new` / `persisting` / `resolved` against the same vehicle's last pass | S | 2 |
| FR-INS-08 | Severity rules are configurable data (component × defect × measurement → severity), not code | S | 2 |

### 5.4 Alerts (`ALR`)

| ID | Requirement | Pri | Phase |
|---|---|---|---|
| FR-ALR-01 | A severity-4 finding creates an **Alert** and sends it through `Notifier` to Mechanical Control for the site's division | M | 1 |
| FR-ALR-02 | Alerts must be **acknowledged**. Unacknowledged alerts escalate after a configurable timeout (TXR → SSE → Control → Sr. DME) | M | 1 |
| FR-ALR-03 | Severity-3 findings go to the review queue of the **next C&W examination point**, with a deadline from the ETA (`TrainRunningProvider`) | S | 1 |

### 5.5 Review (`REV`)

| ID | Requirement | Pri | Phase |
|---|---|---|---|
| FR-REV-01 | A reviewer can **Confirm**, **Change severity**, mark **False positive**, or **Add a missed defect** (draw a box) on a vehicle pass | M | 0 |
| FR-REV-02 | Every review records reviewer, verdict, old/new severity, remarks and timestamp. Reviews are **append-only** (audit trail) | M | 0 |
| FR-REV-03 | `final_severity` of a finding = the latest review's severity, else the AI severity. Vehicle and train roll-ups use final severities | M | 0 |
| FR-REV-04 | Review queue ordered by severity, then deadline, filterable by site, division and C&W point | S | 1 |
| FR-REV-05 | Attach a field photo from a mobile device | C | 2 |

### 5.6 Viewing & UI (`UI`)

| ID | Requirement | Pri | Phase |
|---|---|---|---|
| FR-UI-01 | **MOCK DATA banner** on every page when `data_origin = mock` | M | 0 ✅ |
| FR-UI-02 | **Overview**: API/DB health, site count, recent train passes, adapter modes | M | 0 ✅ |
| FR-UI-03 | **Train passes list** with time, train no., site, vehicle count, status and severity | M | 0 ✅ |
| FR-UI-04 | **Train pass detail**: rake strip (loco → last vehicle) coloured by severity, coverage, consist status | M | 0 |
| FR-UI-05 | **Vehicle inspection view**: deep-zoom image viewer (OpenSeadragon) with toggleable overlays by severity, findings panel (EN/HI), review actions | M | 0 |
| FR-UI-06 | Compare a vehicle with its previous pass (side-by-side / swipe) | S | 2 |
| FR-UI-07 | Live updates (SSE) for new train passes and alerts | S | 1 |
| FR-UI-08 | Hindi + English UI; mobile-friendly installable PWA for TXRs | S | 1 |
| FR-UI-09 | Analytics: defects by type, depot and site; AI precision per class from review verdicts | C | 2 |

### 5.7 Mock mode (`MOCK`)

| ID | Requirement | Pri | Phase |
|---|---|---|---|
| FR-MOCK-01 | **Synthetic image generator** renders side and under-gear views for LHB (FIAT bogie) and freight (CASNUB 22HS) vehicles, with injected defects and exact ground-truth boxes, including wet-lens/mud variants | M | 0 |
| FR-MOCK-02 | **Train simulator CLI** builds a manifest for a chosen rake (22-coach LHB, 58-wagon BOXNHL), uses valid IR vehicle numbers and a realistic severity mix, and runs the full ingestion flow over HTTP | M | 0 |
| FR-MOCK-03 | Simulator options: `--site`, `--train-no`, `--rake lhb|boxnhl`, `--count`, `--rate`, `--seed` (reproducible) | M | 0 |
| FR-MOCK-04 | Ground truth reaches `FixtureInference` **only** through image metadata or a sidecar fixture in storage, never through a side door into the DB | M | 0 |
| FR-MOCK-05 | Optional noise in fixture inference (false-positive rate, miss rate, confidence jitter, latency) to exercise the review flow | S | 1 |

### 5.8 Administration & platform (`ADM`)

| ID | Requirement | Pri | Phase |
|---|---|---|---|
| FR-ADM-01 | `GET /system/info` reports version, environment, data origin and adapter mode per port | M | 0 ✅ |
| FR-ADM-02 | Authentication (JWT, OIDC-ready) and role-based access by zone, division and depot | M | 1 |
| FR-ADM-03 | CRUD for MVIS sites and users | S | 1 |
| FR-ADM-04 | Audit log of security-relevant actions (login, alert acknowledgement, configuration changes) | M | 1 |

---

## 6. Non-functional requirements

| ID | Requirement | Target |
|---|---|---|
| NFR-01 Latency | Last image uploaded → all vehicle jobs complete (mock inference) | ≤ 60 s for a 22-coach rake on a laptop |
| NFR-02 Latency | Severity-4 finding → alert visible in the UI | ≤ 5 s after the job completes |
| NFR-03 Scale | One simulated **600-axle** rake ingested and inspected without errors | Phase 0 load test |
| NFR-04 Integrity | Every raw image has a verified SHA-256, and storage is write-once | 100% |
| NFR-05 Safety | Missing/failed views are never shown as Fine; any severity 4 is visible at train level | Tested invariant |
| NFR-06 Portability | Mock → live switch per port needs only env changes | Contract tests |
| NFR-07 Data residency | Production hosting in India (MeitY-empanelled cloud / AWS ap-south-1) | Phase 3 |
| NFR-08 Accessibility | WCAG 2.1 AA on core screens; severity is never shown by colour alone (label always present) | Phase 1 |
| NFR-09 Quality gates | CI green: ruff, pytest, tsc, eslint, vitest, build, migrations on Postgres | Every PR |
| NFR-10 Observability | Structured JSON logs with `train_pass_id` / `vehicle_pass_id` correlation | Phase 1 |

---

## 7. Architecture

```
MVIS edge agent (later) ─┐
Train simulator (now) ───┴─► Ingestion API ──► Object storage (S3 API; SeaweedFS local)
                                   │
                                   ▼
                              Redis queue ──► Worker: InferenceProvider → DescriptionProvider → severity rules
                                                         │
                                                         ▼
                              PostgreSQL ◄──── findings / roll-ups / alerts ──► Notifier
                                   │
                                   ▼
                          REST API (+SSE) ──► React web / PWA
```

**Ports** (`apps/api/app/ports`): `InferenceProvider`, `DescriptionProvider`, `ConsistProvider`, `TrainRunningProvider`, `Notifier`, `MaintenanceSink`. Storage and queue are infrastructure (S3 API / Redis), real in every environment.

**Stack:** React + TypeScript + Vite + Tailwind + TanStack Query + React Router (web); Python 3.13 + FastAPI + SQLAlchemy 2 + Alembic + ARQ (api/worker); PostgreSQL 16, Redis 7, S3 API. Rationale: [project01.md §12](project01.md).

---

## 8. Data model

Implemented in `apps/api/app/models` (migration `alembic/versions/*_initial_schema.py`).

| Entity | Key | Notes |
|---|---|---|
| `zone`, `division` | code | IR zones incl. DFCCIL |
| `mvis_site` | `MVIS-…` id | station code, division, section, km post, rig config, health |
| `app_user` | uuid | designation, role, zone/division/depot |
| `vehicle` | vehicle_no | stock type, type code, bogie type, owner, base depot, RFID EPC |
| `train_pass` | uuid (+ unique `external_ref`) | site, train no., direction, speed, axle count, status, severity, manifest |
| `vehicle_pass` | uuid | position, id sources, coverage, severity, EN/HI summary, review status |
| `captured_image` | uuid | camera, view, bogie/axle, storage URI, sha256, quality |
| `finding` | uuid | component, defect type, geometry, measurement, confidence, ai/final severity, model version, source ai/human |
| `review` | uuid | verdict, new severity, remarks, reviewer (append-only) |
| `alert` *(Phase 1)* | uuid | finding, recipients, channel, ack, escalation level |

Every table has `data_origin`, `created_at` and `updated_at`.

---

## 9. API surface

Base path `/api/v1`. OpenAPI at `/docs`. ✅ = implemented.

| Method & path | Purpose | Req |
|---|---|---|
| `GET /health` ✅ | Liveness + DB check | — |
| `GET /system/info` ✅ | Version, env, data origin, adapters | FR-ADM-01 |
| `GET /zones` ✅, `GET /sites` ✅ | Master data | — |
| `GET /train-passes` ✅ | Recent passes | FR-UI-03 |
| `POST /ingest/train-passes` ✅ | Manifest → presigned uploads | FR-ING-01..03 |
| `POST /ingest/train-passes/{id}/complete` ✅ | Verify checksums, enqueue jobs | FR-ING-04..05 |
| `GET /train-passes/{id}` ✅ | Pass + vehicle passes (rake strip) | FR-UI-04 |
| `GET /vehicle-passes/{id}` ✅ | Images (presigned GET), findings, reviews | FR-UI-05 |
| `POST /findings/{id}/reviews` ✅ | Add a review verdict | FR-REV-01..03 |
| `POST /vehicle-passes/{id}/findings` ✅ | Human-added missed defect | FR-REV-01 |
| `GET /vehicles/{vehicle_no}/passes` | Vehicle history | FR-VEH-04 |
| `GET /review-queue` | Ordered queue | FR-REV-04 |
| `GET /alerts`, `POST /alerts/{id}/ack` | Alerts | FR-ALR-01..02 |
| `GET /events` (SSE) | Live updates | FR-UI-07 |

### Contracts
- `manifest.v1` ✅: MVIS site → ingestion.
- `inference-result.v1` *(Phase 0)*: `{model_version, quality_ok, findings[{component, defect_type, geometry, confidence, severity, measurement?}]}`. Both the mock and live `InferenceProvider` must produce it.
- `fixture.v1` *(Phase 0)*: ground truth that ships with each synthetic image (same shape as `inference-result.v1`).

---

## 10. Testing strategy

| Level | Tooling | Covers |
|---|---|---|
| Unit | pytest, Vitest + RTL | Check-digit validation, severity roll-up, adapters, components |
| API / integration | pytest + httpx against Postgres + SeaweedFS (CI services) | Ingestion → complete → jobs → findings |
| Contract | JSON Schema validation | Manifest, fixture, inference result; mock and live adapters |
| End to end | Playwright | Simulator run → train visible → open vehicle → review → severity updates |
| Load | Simulator `--rake boxnhl --count N` | NFR-01, NFR-03 |

Required invariant tests: NFR-05 (never Fine on missing views), FR-INS-06 (re-run keeps human reviews), FR-ING-06 (write-once).

---

## 11. Open questions

1. First pilot target: DFCCIL freight (uniform CASNUB fleet) or a zonal railway with mixed stock? *Assumed: build both rake types in mock mode and decide before Phase 2.*
2. Exact RDSO MVIS camera layout and image formats per vendor → manifest `v2` when known.
3. Hosting choice for production (own MeitY-empanelled cloud vs RailTel).
4. Who may hold or stop a train on a severity-4 alert in the pilot division, and how is it recorded today?
