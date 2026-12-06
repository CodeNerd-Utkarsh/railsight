# RailSight — Delivery Plan

| | |
|---|---|
| **Version** | 0.1 · 2026-12-06 |
| **Spec** | [`spec.md`](spec.md) (requirement IDs referenced below) |
| **Research / vision** | [`project01.md`](project01.md) |
| **Tracking** | [GitHub Project #3](https://github.com/users/CodeNerd-Utkarsh/projects/3) · [Milestones](https://github.com/CodeNerd-Utkarsh/railsight/milestones) · [Issues](https://github.com/CodeNerd-Utkarsh/railsight/issues) |

This plan says **in what order** we build RailSight, **what "done" means**, and **how progress stays visible**. It is a living document: update it whenever scope or order changes, in the same PR as the change.

---

## 1. Phases & milestones

| Phase | Milestone | Goal (exit criteria) | Issues | Status |
|---|---|---|---|---|
| **0 – Foundations** (mock mode) | **M0 · Skeleton** | Monorepo runs locally: UI ↔ API ↔ Postgres. Infra in compose. CI green. Spec + plan written | #1, #12 | ✅ Done |
| | **M1 · First simulated train** | `make simulate RAKE=lhb` → a 22-coach LHB rake appears in *Train passes* with real uploaded synthetic images in S3 storage | #3, #2, #7, #4, #5 | ✅ Done |
| | **M2 · Findings & review loop** | Mock AI findings with overlays. Rake strip by severity. Engineer can confirm/correct/add findings and severities update. E2E + 600-axle load test pass → **Phase 0 exit** | #6 ✅, #11 ✅, #8 ✅, #9 ✅, #10 ✅, #13 ✅ | ✅ Done |
| **1 – Operational workflow** | **M3 · Operational workflow** | Login + RBAC, critical alerts with ack/escalation, review queue by ETA, live updates, Hindi/PWA, audit log → **pilot-ready demo** | #14–#19 | ⏳ Next |
| **2 – Intelligence** | M4 *(to be issued)* | Comparison with previous passes, wear trends, configurable rule engine, analytics, active-learning export | — | Backlog |
| **3 – Live readiness** | M5 *(to be issued)* | Live adapter implementations behind contract tests, India-region deployment, security hardening, first real MVIS integration | — | Backlog |

> Phases 2–3 get issues once M3 is close, so the board shows only work we're committed to.

---

## 2. Milestone M1 — First simulated train

**Order and dependencies**

```mermaid
flowchart LR
  I3["#3 S3 storage adapter"] --> I2["#2 Ingestion API"]
  I7["#7 Vehicle master + check digit"] --> I5["#5 Train simulator"]
  I4["#4 Synthetic image generator"] --> I5
  I2 --> I5
```

| # | Task | Requirements | Key deliverables | Est. |
|---|---|---|---|---|
| **#3** | Object storage adapter | FR-ING-04, FR-ING-06, NFR-04 | `app/storage.py`: boto3 S3 client (SeaweedFS locally), presigned PUT/GET, `head` + SHA-256 verify, refuse overwrite. Integration test against compose storage | 0.5 d |
| **#2** | Ingestion API | FR-ING-01…05 | `POST /ingest/train-passes` (JSON Schema validation via `jsonschema`), idempotent by `external_ref`, presigned URLs per image; `POST …/complete` verifies checksums, sets `queued`, enqueues per-vehicle jobs (ARQ). Tests: valid, invalid (422), idempotent re-send, tampered image | 1.5 d |
| **#7** | Vehicle master + check digit | FR-VEH-01, FR-VEH-02 | `app/domain/vehicle_numbers.py` (11-digit wagon validation + check digit, coach number parsing), vehicle master seed for simulated rakes, linking by RFID → OCR | 1 d |
| **#4** | Synthetic image generator | FR-MOCK-01, FR-MOCK-04 | `tools/image-gen` (Python + Pillow): side + under views for LHB FIAT and CASNUB 22HS; defect injectors (missing brake block, broken spring, hanging part, thin flange, open box cover…); wet-lens/mud variants; emits PNG + `fixture.v1` JSON; deterministic by seed | 2 d |
| **#5** | Train simulator CLI | FR-MOCK-02, FR-MOCK-03 | `tools/simulator`: `--rake lhb|boxnhl --site --train-no --count --rate --seed`; builds `manifest.v1`, uploads images + fixture sidecars over HTTP, calls `/complete`; `make simulate` | 1.5 d |

**M1 demo (✅ achieved):** `make up migrate seed && make simulate RAKE=lhb` → refresh *Train passes* and see the new pass with status `queued`, 22 vehicles and 7 views each in storage.

---

## 3. Milestone M2 — Findings & review loop (Phase 0 exit)

```mermaid
flowchart LR
  I6["#6 Pipeline worker"] --> I9["#9 Vehicle viewer"]
  I11["#11 Typed TS client"] --> I8["#8 Rake strip"]
  I11 --> I9
  I9 --> I10["#10 Review actions"]
  I6 --> I10
  I10 --> I13["#13 E2E + load test"]
  I8 --> I13
```

| # | Task | Requirements | Key deliverables | Est. |
|---|---|---|---|---|
| **#6** ✅ | Inspection pipeline worker | FR-INS-01…06, NFR-01, NFR-05 | `app/worker.py` + `app/services/inspection.py` (ARQ, `make worker`): per-vehicle job → `InferenceProvider` (fixture) → `DescriptionProvider` (templates EN/HI) → severity roll-up (vehicle/train) → status `complete`; retry-safe; `inference-result.v1` schema + contract test | 2 d |
| **#11** ✅ | Typed API client | NFR-09 | `openapi-typescript` generation script, generated types committed, CI drift check | 0.5 d |
| **#8** ✅ | Train pass detail / rake strip | FR-UI-04 | `GET /train-passes/{id}`; `/train-passes/:id` page with severity-coloured strip, coverage, consist status | 1 d |
| **#9** ✅ | Vehicle inspection viewer | FR-UI-05 | `GET /vehicle-passes/{id}` with presigned image URLs; OpenSeadragon viewer, SVG overlays by severity, findings panel EN/HI toggle | 2 d |
| **#10** ✅ | Review actions | FR-REV-01…03 | `POST /findings/{id}/reviews`, `POST /vehicle-passes/{id}/findings`; append-only reviews; final-severity roll-up; UI buttons + draw-box for missed defects | 2 d |
| **#13** ✅ | E2E + load tests | NFR-01, NFR-03, NFR-05 | Playwright happy path in CI (compose services); 600-axle BOXNHL load script with timing report; invariant tests | 1.5 d |

**Phase 0 exit demo:** simulate an LHB and a BOXNHL rake → a critical "brake block missing" appears in red on the rake strip → open the vehicle, see the box on the image → mark one finding as false positive and add a missed defect → train severity updates.

---

## 4. Milestone M3 — Operational workflow (Phase 1)

| # | Task | Requirements | Est. |
|---|---|---|---|
| **#14** | Authentication + RBAC (JWT, seeded mock users, OIDC-ready) | FR-ADM-02 | 2 d |
| **#15** | Critical alerts: notify (mock in-app + Mailpit), acknowledge, escalate | FR-ALR-01, FR-ALR-02 | 2 d |
| **#16** | Review queue by severity and ETA to the next C&W point | FR-REV-04, FR-ALR-03 | 1.5 d |
| **#17** | Live updates via SSE | FR-UI-07, NFR-02 | 1 d |
| **#18** | Hindi + English UI, installable PWA | FR-UI-08, NFR-08 | 2 d |
| **#19** | Audit log + structured JSON logging | FR-ADM-04, NFR-10 | 1 d |

Order: #14 first (everything else needs a user), then #15 → #17, with #16, #18 and #19 in parallel.

---

## 5. Repo conventions

**Layout**
```
apps/api        FastAPI app, models, migrations, ports/adapters
apps/api/app/worker.py  ARQ inspection worker (same package as the API; `make worker`)
apps/web        React app
tools/image-gen Synthetic image generator (M1)
tools/simulator Train simulator CLI (M1)
packages/contracts  JSON Schemas (manifest, fixture, inference-result)
docs/           spec.md · plan.md · project01.md · adr/ (decision records)
```

**Branches & commits**
- `main` is always releasable and protected by CI.
- One branch per issue: `feat/2-ingestion-api`, `fix/…`, `docs/…`, `chore/…`.
- Conventional commits: `feat(api): add ingestion endpoint (#2)`.
- PR title references the issue, and the body says `Closes #N`. Squash-merge.

**Decisions** that are hard to reverse go in `docs/adr/NNNN-title.md`. Already made (to back-fill as ADRs): Python API + TS web, ports & adapters for mock/live, SeaweedFS for local S3, VARCHAR enums (no native PG enums), UUID keys.

---

## 6. Definition of Done (every issue)

- [ ] Meets the issue's acceptance criteria and the linked FR/NFR IDs
- [ ] Tests added (unit + integration where I/O is involved). CI green (ruff, pytest, tsc, eslint, vitest, build, migrations)
- [ ] No mock-only branches in domain code. New external dependencies go behind a port with mock + live stub
- [ ] Migrations included for model changes, and they upgrade cleanly on Postgres
- [ ] API changes reflected in OpenAPI → regenerated TS types (after #11)
- [ ] `spec.md` / `plan.md` / README updated if behaviour or scope changed
- [ ] Issue closed by the PR, and the board item moved to **Done**

---

## 7. Keeping the board in sync

| When | Action on the [Project board](https://github.com/users/CodeNerd-Utkarsh/projects/3) |
|---|---|
| Work starts on an issue | Status → **In Progress**, assign to me, set Iteration |
| PR opened | Link the PR to the issue (`Closes #N`) |
| PR merged | Issue auto-closes → Status **Done** (built-in workflow) |
| New work discovered | New issue with phase label + milestone, added to the board in **Todo** |
| Milestone finished | Short status update on the project ("Add status update"), plus the next milestone's demo note |

**Labels:** `phase-0`, `phase-1`, `api`, `web`, `infra`, `mock-data`, `test`, `docs`.

---

## 8. Risks to the plan

| Risk | Impact | Mitigation |
|---|---|---|
| Synthetic images look too artificial to be useful for demos | Medium | Start with clean line-art (M1); add CC-licensed real photos with attribution later (needs approval of each source) |
| Corporate network TLS interception slows dependency installs | Low | `UV_NATIVE_TLS=1`, `NODE_USE_SYSTEM_CA=1` documented. CI is unaffected |
| Image volume (600-axle rake) is heavy on a laptop | Medium | Generator caches by seed. Simulator reuses rendered images across vehicles with jittered fixtures |
| Scope creep into ML before the loop works | High | ML stays out until Phase 0 exit. Only fixture inference until M3 is done |
| No access to IR systems/data for live adapters | High (Phase 3) | Contracts + mock adapters first. Pursue RDSO/DFCCIL/CRIS contacts in parallel; doesn't block Phases 0–2 |

---

## 9. Changelog

| Date | Change |
|---|---|
| 2026-12-06 | #13 → **M2 done, Phase 0 exit**. Playwright happy path (simulate → critical → false positive → train severity updates) and a 600-axle load test (`boxnhl-lh-600`: 149 vehicles, 745 images) run in a CI `e2e` job on the full compose stack. Laptop: upload 2.6 s, inspection 1.1 s, 0 errors, all severities match ground truth; LHB inspection 0.5 s (NFR-01 ≤ 60 s) |
| 2026-12-06 | #10 reviews: confirm / change severity / false positive (remarks required) / draw a missed defect; append-only reviews with old→new severity; final severities drive vehicle + train roll-ups; Phase 0 "acting as" user via `X-User-Id` |
| 2026-12-06 | #9 vehicle viewer: `GET /vehicle-passes/{id}` with presigned image URLs; `/vehicle-passes/:id` with OpenSeadragon (canvas drawer, no bucket CORS needed), severity-coloured boxes, camera tabs with quality state, EN/HI findings panel, prev/next vehicle |
| 2026-12-06 | #8 rake strip: `GET /train-passes/{id}`; `/train-passes/:id` page with severity strip, critical banner, EN/HI vehicle panel, ID flags, attention filter; polls until complete |
| 2026-12-06 | #11 typed client: `make api-types` writes `packages/contracts/openapi.json` and `apps/web/src/lib/api-types.ts`; CI fails on drift in either |
| 2026-12-06 | #6 inspection worker: fixture inference read from PNG chunks in S3, severity rules, EN/HI template descriptions, vehicle/train roll-up, retry-safe re-runs, `inference-result.v1` contract. Live: 59-wagon BOXNHL inspected in ~4 s; results match simulator ground truth |
| 2026-12-06 | M1 done: storage (#3), ingestion (#2), vehicle numbers (#7), synthetic images (#4), simulator (#5). Live demo: LHB 115 images + BOXNHL 295 images ingested and verified; 82/82 vehicles identified |
| 2026-12-06 | v0.1. M0 done (#1 skeleton). Spec + plan (#12). Milestones M0–M3 created, issues #2–#19 planned |
