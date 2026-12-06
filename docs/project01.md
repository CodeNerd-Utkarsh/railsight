# RailSight — AI Visual Rail Inspection Platform for Indian Railways

> **Working title.** A cloud platform (server + engineer-facing UI) built for **Indian Railways (IR) and DFCCIL**. It receives high-definition images of the running gear and underframe of moving goods and passenger trains from a wayside **MVIS (Machine Vision based Inspection System)** station. It runs AI inspection coach by coach and wagon by wagon, groups the findings into **inspection bundles** with severity flags, and gives **C&W (Carriage & Wagon) engineers and Train Examiners (TXR)** at the next examination point and at the base depot a fast screen to **confirm, change or reject** each finding.

---

## 1. Problem & Vision

On IR today, under-gear examination is mostly **manual**:
- **Rolling-in / rolling-out examination** of passing trains by C&W staff standing beside the track at nominated stations, often at night, in rain, fog or 45 °C heat, while the train moves.
- **Pit-line examination** at coaching depots (primary/secondary maintenance) and **intensive / end-to-end examination** of freight rakes in yards before a **Brake Power Certificate (BPC)** is issued.

These checks are slow and depend on the person doing them. **Hanging, loose or missing parts**, broken springs, missing brake blocks and wheel defects get through, and they cause derailments, hot axles, detachments and delays. IR has brought consequential train accidents down from **135 in 2014-15 to 31 in 2024-25**. The next gains have to come from technology-driven, condition-based inspection.

**Vision:** every train passing an MVIS station is inspected fully and consistently, with a recorded result, within minutes. The **TXR at the next C&W point** gets a ready-to-act list instead of searching blind. The **home depot** gets a growing health history for every coach and wagon. This fits the Ministry's stated direction: AI/ML-based MVIS, OMRS, WILD and the new **Rail Tech Policy (adopted 26 Feb 2026)** to speed up adoption of emerging technology.

**Positioning:** RDSO specifies MVIS hardware (**RDSO-SPN-RE-MVIS-2018 Rev.1**), and IR is still at the pilot stage. RailSight aims to be the **cloud, review and workflow layer that works with any hardware vendor**: ingestion, AI, alerting, TXR review UI and integration with IR IT systems. Any MVIS hardware vendor can plug into it, and it brings OMRS/WILD/HAHW alerts into the same per-vehicle view.

---

## 1.1 Assumptions, Constraints & Delivery Approach (agreed 2026-12-06)

| # | Assumption / constraint | What it means for the build |
|---|---|---|
| **A1** | **We have no camera systems and no LLM/vision model** today | Every external dependency is behind an **interface (port)** with a **mock adapter** now and a **live adapter** later |
| **A2** | **Dummy data and images** in our DB bring the server and UI to life | A reproducible **seed dataset** plus a **train simulator** that feeds the system *through the real ingestion API* |
| **A3** | When not in mock mode, the same app must **run on real data and images and be fully operational** | No mock-only shortcuts in business logic. Mock and live share the same API, queue, storage, DB schema and UI. Switching is **configuration, not code** |
| **A4** | The **GitHub Project** ([RailSight board](https://github.com/users/CodeNerd-Utkarsh/projects/3)) is kept up to date with progress | Every piece of work is a project item. Status moves Todo → In Progress → Done as work happens. Roadmap phases = iterations |

### Mock mode architecture — "ports & adapters"

```mermaid
flowchart LR
  subgraph Sources["Input side"]
    SIM[Train Simulator CLI<br/>mock MVIS station] -->|same manifest + upload API| ING
    MVIS[Real MVIS edge agent<br/>later] -.->|same API| ING
  end
  ING[Ingestion API] --> ST[(Object storage<br/>MinIO locally = S3 in prod)]
  ING --> Q[[Queue]] --> PIPE[Inspection pipeline]
  PIPE --> INF{{InferenceProvider}}
  INF -->|mock| FX[Fixture inference<br/>pre-labelled findings]
  INF -.->|live| ML[Detectors + VLM]
  PIPE --> DB[(PostgreSQL)] --> API[Backend API] --> UI[Web / PWA UI]
```

| Port (interface) | Mock adapter (now) | Live adapter (later) |
|---|---|---|
| **CaptureSource** | **Train Simulator CLI**: generates a train pass (LHB rake / BOXNHL rake), builds the manifest, uploads images to the **real ingestion API** | RDSO-spec MVIS vendor edge agent |
| **InferenceProvider** (detection) | **Fixture inference**: reads the ground-truth findings that ship with each seed image. Optional noise (false positives, misses, confidence jitter, latency) to test the review flow | Detector/segmentation models (ONNX/Triton) |
| **DescriptionProvider** (LLM/VLM) | **Template generator**: EN/HI text built from the defect catalogue ("Brake block missing on bogie 2, axle 3, left side") | VLM (Claude or a self-hosted model) |
| **ConsistProvider** | Seed JSON of rakes and vehicles | FOIS / ICMS adapter (CRIS) |
| **TrainRunningProvider** (ETA to next C&W point) | Timetable fixture + simulated delay | NTES / ICMS |
| **Notifier** | In-app notifications + local mail catcher (Mailpit) + console | FCM push, DLT-registered SMS, email |
| **MaintenanceSink** | Local `maintenance_entry` table | CRIS maintenance apps |
| **Object storage** | **Not mocked.** SeaweedFS (S3-compatible) locally | AWS S3 / MeitY-empanelled S3-compatible storage |

**Rules that keep "mock" honest (A3)**
1. **Same code path:** simulator data enters through the same `POST /ingest/train-passes` + signed-upload flow a real station will use. There is no direct DB seeding for train passes, only for master data (stations, vehicles, users).
2. **No `if (mock)` in domain logic.** Adapters are chosen at startup from config, e.g. `RAILSIGHT_INFERENCE=mock|live`, `RAILSIGHT_NOTIFIER=mock|live`. Each can be switched **on its own** (e.g. real storage + mock inference).
3. **Every record has `data_origin: mock | live`**, the UI shows a clear **"MOCK DATA" banner**, and mock and live data live in **separate environments/databases**. They are never mixed.
4. **Contract-first:** the upload manifest and the inference result are **versioned JSON Schemas**. Both mock and live adapters must pass the same **contract tests**.
5. **Realistic scale:** the simulator can push a 600-axle rake and N trains per hour, so performance is tested before real hardware arrives.

### Dummy dataset plan
- **Master data:** a few MVIS sites at real IR station codes (public info), zones and divisions, users with IR designations (TXR, SSE C&W, Mech Control, Sr. DME). All people are fictional.
- **Rakes:** one **LHB passenger rake** (~22 coaches, FIAT bogies) and one **BOXNHL freight rake** (58 wagons, CASNUB 22HS). Vehicle numbers follow IR formats, and **wagon numbers carry a valid check digit**. They are synthetic, not real vehicles.
- **Findings mix matching real-world ratios:** most vehicles 🟢, some 🟡, a few 🟠, rare 🔴, plus some ⚪ *Not inspected* (wet/muddy lens). Several **previous passes** per vehicle so history and trend screens have data.
- **Images, in order:**
  1. **Synthetic under-gear renders** (generated by our own script: bogie/wheel/spring/brake-block line art with injected defects). No licensing issues, and the **ground-truth boxes are known exactly**. *Start here.*
  2. **CC-licensed real photos** (e.g. Wikimedia Commons bogie photos), stored with attribution metadata, hand-annotated. Downloaded only after the user approves each source.
  3. **Public rail-defect datasets / IR pilot data** later, for training real models.

### Local dev stack
`docker compose`: PostgreSQL, SeaweedFS (S3 API), Redis, Mailpit; API, worker and web run via `make`. Command: `make seed && make simulate TRAIN=lhb` brings the UI to life.

### "Live-ready" definition of done
- [ ] All ports have a live adapter stub with contract tests passing against the mock
- [ ] Manifest + inference JSON Schemas versioned (`v1`) and published in the repo
- [ ] Simulator load test: 600-axle rake ingested and inspected end to end within the target latency
- [ ] Switching one adapter from mock to live needs **only config changes**

---

## 2. Indian Railways Context (research)

### 2.1 Current state of automated rolling-stock inspection on IR
| System | What it does | Status on IR (latest public info) |
|---|---|---|
| **MVIS** – Machine Vision based Inspection System | High-res images of the **under-gear of moving trains**. AI/ML flags **hanging, loose or missing components** and raises real-time alerts | **Pilot:** 3 systems in **NFR**, 2 in **DFCCIL**, 1 in **SECR** (PIB, March 2026). **MoU IR–DFCCIL (July 2025)**: DFCCIL to procure, install, test and commission **4 more MVIS** on the IR network for freight stock. **RDSO** is developing MVIS with industry through an **EoI** |
| **OMRS** – Online Monitoring of Rolling Stock | Wayside **acoustic** monitoring of **bearing and wheel** health | **25 systems** installed. Alerts are linked to IR maintenance apps so they **reach the concerned maintainer** |
| **WILD** – Wheel Impact Load Detector | Measures impact loads from wheel flats and defects | **24 systems** installed |
| **HAHW** – Hot Axle Box / Hot Wheel detectors | Infrared temperature of axle boxes and wheels | Railway Board plan for the **first 100 detectors** on trunk routes (NDLS-MAS 25, NDLS-HWH 19, NDLS-BCT 12, HWH-CSTM 17, HWH-MAS 8, CSTM-MAS 19) |
| **RFID tagging (AIDC)** | Passive RFID tags on rolling stock, GS1 EPC Gen2 based, read by trackside readers | ~**1.94 lakh wagons** tagged (Railway Board, 2023). Coaches and locos also planned |

### 2.2 The RDSO / DFCCIL MVIS requirement (what the hardware will send us)
From the RDSO spec and the DFCCIL EoI (HQ/MECH/MVIS/EOI/2021):
- **All-weather** system for **all rolling-stock types**.
- Train speed **5–100 km/h**, train length **up to 600 axles**.
- Must log **date/time, speed and axle count** for each train pass.
- Typical camera layout described by DFCCIL: **6 weather-protected area-scan cameras** for the side views plus a **line-scan camera between the sleepers** for the underframe.
- Detection goal: **hanging, loose or missing parts** (main class), with alerts while the train is still running.

➡️ **Design implication:** our ingestion API and manifest must accept exactly this: train pass metadata (timestamp, speed, axle count, direction), per-camera image streams, and vehicle split. Aim to **meet or exceed the RDSO spec**, so we can partner with any RDSO-approved MVIS vendor.

### 2.3 Rolling stock we must understand
| Stock | Bogie | Key under-gear items to inspect |
|---|---|---|
| **ICF coaches** (older design, being phased out; last built Jan 2018) | ICF all-coil bogie | Primary/secondary coil springs, **dashpots**, bolster, equalising stays, safety straps/loops, **clasp brake blocks**, BMBC (bogie-mounted brake cylinder), axle box |
| **LHB coaches** (standard since 2018, up to 160 km/h) | **FIAT bogie** | Primary springs + control arm, secondary **flexicoil springs**, vertical/lateral **dampers**, **yaw dampers**, **axle-mounted disc brakes – calipers & pads**, WSP speed sensors, earthing, anti-roll bar, CBC coupler |
| **Vande Bharat / EMU / MEMU** | Distributed traction bogies | Traction motors, gear cases, under-slung equipment boxes, cable harnesses, disc brakes, air springs |
| **Freight wagons** – BOXNHL, BCN/BCNHL, BTPN, BOBRN, BLC, flat container wagons, etc. | **CASNUB 22HS** (and variants) | Side frames, bolster, **load-bearing & snubber springs**, elastomeric pads, adapters, **brake beam & K-type/composite brake blocks**, **CBC knuckle/lock**, side bearers, hand-brake gear, bottom discharge doors (hoppers) |
| **Locomotives** (WAG-9/12, WAP-7, WDG-4 …) | Loco bogies | Traction motor suspension, gear case, sanding gear, cattle guard, brake rigging |

### 2.4 Vehicle identification schemes on IR
- **Freight wagons:** **11-digit number** (since 2003 Railway Board circular). Digits 1–2 = wagon type, 3–4 = owning railway/entity (e.g. CONCOR = 25), 5–6 = year of manufacture, 7–10 = serial, 11 = **check digit**. ➡️ Validate the check digit after OCR.
- **Coaches:** **5-digit** number (year code + serial/type), with **6-digit** variants on LHB and some zones. Also stencilled **coach type code** (e.g. LWACCW, LWSCN, GS) and **owning zone/base depot**.
- **RFID (AIDC)** tags readable at the MVIS site. Use **RFID + OCR of the painted number + planned consist from FOIS/ICMS** and show any mismatch.

### 2.5 IR IT systems to integrate with (CRIS ecosystem)
| System | Use for us |
|---|---|
| **FOIS** (Freight Operations Information System) | Freight rake consist, wagon details, origin/destination, next examination point |
| **ICMS** (Integrated Coaching Management System) | Passenger train running and coaching data |
| **IR coaching/wagon maintenance applications** (CRIS) | Push confirmed defects as **sick-marking / maintenance entries**, as OMRS already does |
| **NTES / train running data** | ETA at the next station, which sets the review deadline |
| **RFID / AIDC servers** | Vehicle identity read at the site |

> Exact APIs and data-sharing permissions must be obtained from **CRIS / Railway Board**. Plan adapters, and assume nothing is available on day one (fall back to CSV/manual consist upload).

### 2.6 Indian operating realities that shape the design
- **Weather:** monsoon rain and spray, waterlogging, dust storms (NWR/NR), fog (Indo-Gangetic winter), 45 °C+ heat, and **mud and oil-covered under-gear** → strong image-quality gate and an honest *Not inspected* state.
- **Very high traffic density:** trunk routes can carry 100+ trains a day, and freight rakes are long (58-wagon BOXNHL ≈ 232 axles; DFC long-haul rakes up to 600 axles).
- **Connectivity:** stations may only have **4G/RailTel fibre** with limited uplink → **edge triage + priority upload**.
- **Users:** TXR and C&W staff use **Android phones and tablets** in the field → mobile-first review, **Hindi + English UI** (regional languages later), large touch targets, works on slow networks.
- **Organisation:** Zones → Divisions → **Sr. DME/C&W**, **SSE/C&W** at depots, **Divisional Mechanical Control**, and C&W examination points (TXR depots).
- **Compliance:** **RDSO** approval and vendor registration, **CRS** (Commission of Railway Safety) for accident inquiries, **DPDP Act 2023**, **CERT-In** incident and log-retention directions, and IR data residency → host on a **MeitY-empanelled cloud in India**.

---

## 3. What the world's best systems do (benchmark)

| System / Operator | Region | What it inspects | Lessons for us |
|---|---|---|---|
| **Duos Technologies – RIP®** | USA | 360° incl. undercarriage: spring nests, axles, brake parts, bolsters, wheels, thermal | AI **at the trackside edge** on GPU. Captures up to **125 mph**. **Many narrow AI modules**, each licensed separately |
| **Norfolk Southern – DTI portals** (with Georgia Tech) | USA | Whole-train mechanical defects; Wheel Integrity System | **25,000+ defects in 2024, ~85–87 Tier-1 critical**. **~99% are low-level**. Humans in a central operations centre review AI flags |
| **Wabtec KinetiX (ex-Beena Vision)** – BrakeView, TreadView, WheelView | Global, 200+ sites | Brake-shoe presence, thickness, wear and key; wheel tread, flange and profile | **Measurements**, not just labels. Uses rules **across multiple passes**, because small defects aren't seen on every pass |
| **China TFDS / TEDS** + Huawei Pangu | China | Running gear and underframe of freight and EMU | **Filters out more than 95% of fault-free images**. Claims 70+ wagon types and 430+ fault types (vendor figures). Images must be aligned to correct for **speed distortion** |
| **JR East** | Japan | Underfloor: loose mounts, rotated handles | Line-scan camera + line lights + laser Doppler speed sensor. **False positives** were the main problem, fixed with image correction and per-component thresholds |
| **Siemens VEMS / Alstom (UK – Southeastern)** | UK | Underframe, brake pads, wheels, pantograph | **RFID on the axle** for identification. Enables **condition-based maintenance** |
| **Classic wayside detectors** (HBD, ABD, WILD, WPMS) | Everywhere | Bearings, wheel impacts, profiles | **Sensor fusion** per vehicle (WILD + HBD → failing bearings) |

### Key takeaways for IR
1. **Human-in-the-loop is the norm.** AI flags and an authorised person (TXR / SSE C&W) decides. Make engineer review the core of the product.
2. **Use narrow specialised detectors**, one per component and stock type (ICF ≠ LHB ≠ CASNUB).
3. **Filter at the edge.** IR traffic volume means humans must see only likely faults.
4. **False positives kill adoption, and false negatives cause accidents.** Measure both separately for every class.
5. **Compare passes over time.** The same coach or wagon passes the same MVIS again and again, so detect what *changed*.
6. **Identification is foundational:** RFID + OCR + FOIS/ICMS consist.

---

## 4. Corrections & upgrades to the original idea

| Original idea | Recommendation | Why |
|---|---|---|
| An **LLM** examines images and circles the problem | **Hybrid:** (1) specialised **detection/segmentation models** (YOLO / RT-DETR / SAM-style) find components and defects with exact boxes and confidence scores. (2) A **VLM** writes descriptions and summaries (English + Hindi). (3) A **rules engine** maps findings to severity using RDSO / IR maintenance manual limits | LLMs/VLMs are poor at exact localisation and can hallucinate. Research VLMs reach ~88% on railway fault diagnosis, which is fine for explanations but not as the only judge |
| LLM "puts a circle" on the image | Store annotations as **geometry** and draw them as **UI overlays**. Never draw on the original | Raw images stay intact as **evidence for CRS inquiries**, and engineers can adjust or add boxes |
| Cameras are a "non-redundant source of truth" | **Immutable** raw images with **SHA-256**, write-once storage and lineage. Monitor camera and lighting health. Add an explicit **"Not inspected"** status | A dirty lens in the monsoon must **never be reported as "Fine"** |
| Images sent "immediately to cloud" | **Edge first**: vehicle split, quality check, triage. **Priority upload** of likely-critical vehicles | 600-axle rakes and limited uplink. Critical alerts must arrive before the train reaches the next C&W point |
| Four severity flags | Keep them, add **"Not inspected"**, and map each to an **IR action** (sick-marking, examination at the next TXR point, ROH/POH note) with a deadline | Severity must tell someone what to do and by when |
| Engineers judge "accurate or hoax" | Structured **review verdict**: Confirmed / Severity changed / False positive / **Missed defect added** → **active learning** | Everyday TXR work becomes training data for Indian stock and conditions |
| Coach by coach | Yes, and also **compare with the vehicle's previous passes** and show trends (brake-block and pad wear) | Turns MVIS into predictive maintenance for depots |

---

## 5. Inspection Scope — Component & Defect Catalogue (v1)

> Default severities are **starting points**. They must be validated with RDSO and the **IR maintenance manuals** for each stock type (ICF/LHB coaching maintenance manuals, Wagon Maintenance Manual, CAMTECH/RDSO instructions), and with the target zone's C&W branch.

### 5.1 Wheelset & axle (both sides)
| Defect | Default severity |
|---|---|
| Wheel flat / shelled tread / skidded wheel | 2–4 by size |
| Thin / sharp / high flange (profile) | 3–4 |
| Flange chip or gouge; cracked or broken rim/disc | **4** |
| Tread spalling, built-up tread | 2–3 |
| Axle box front cover / end cap missing or loose, bolts missing | 3–4 |
| Grease oozing from the axle box (possible hot box) | 2–3 → combine with **OMRS/HAHW** |

### 5.2 Suspension ("shocker springs")
| Defect | Applies to | Default severity |
|---|---|---|
| Broken or cracked coil spring (primary/secondary/load-bearing/snubber) | All | **4** |
| Missing or displaced spring in the nest | All (esp. CASNUB) | 4 |
| Dashpot leaking or damaged | ICF | 2–3 |
| Hydraulic damper (vertical/lateral/yaw) leaking, broken mount, missing | LHB / EMU | 2–3 |
| Air spring burst or deflated | EMU / Vande Bharat | 3–4 |
| Elastomeric pad perished or displaced; side bearer missing | Freight | 2–3 |

### 5.3 Brake assembly
| Defect | Applies to | Default severity |
|---|---|---|
| Brake block missing | ICF / freight | **4** |
| Brake block worn below limit, uneven wear | ICF / freight | 2–3 (measure + trend) |
| Brake pad missing or worn; caliper damaged | LHB / EMU disc brakes | 3–4 |
| Brake block key / split pin / cotter missing | All | 3–4 |
| **Brake beam / hanger / pull rod hanging or broken** | All | **4** |
| Brake cylinder / BMBC / air hose damaged or hanging | All | 3–4 |
| Hand brake left on (skid mark, block in contact) | Freight | 3 |

### 5.4 Electrical (coaches / EMU / Vande Bharat / locos)
| Defect | Default severity |
|---|---|
| Hanging or loose cable, damaged conduit, chafing | 3–4 |
| Earthing brush or strap damaged | 2–3 |
| Under-slung equipment box cover (battery box, inverter, EOG/HOG junction box) open, missing or loose | 2–3 |
| Traction motor / gear case / alternator mount loose; oil leak | 3–4 |
| Burn or arcing marks | 3 |

### 5.5 Underframe & couplers — *the main MVIS class on IR*
| Defect | Default severity |
|---|---|
| **Hanging, loose or missing parts** (any underframe fitting, safety strap/loop, bracket) | 3–4 |
| CBC knuckle, lock or uncoupling lever damaged or missing; draft gear | 3–4 |
| Foreign object caught in the bogie (debris, cattle-run remains, wire) | 3–4 |
| Bottom discharge door open or unlatched (hopper wagons) | 3–4 |
| Bogie frame / side frame / bolster crack | **4** |
| Body or underframe corrosion or crack | 1–3 |

---

## 6. Severity Model (mapped to IR practice)

| Level | Label | Meaning | IR action | Response target (proposal) |
|---|---|---|---|---|
| **0** | ⚪ Not inspected | Image missing, blurred, mud-covered or too poor to judge | Manual check by TXR at the next C&W point | Flag immediately |
| **1** | 🟢 Fine & Operational | No defect above threshold | None | — |
| **2** | 🟡 Operational, maintenance needed | Wear or minor defect within safe limits | Maintenance entry for the **base depot** (next primary/secondary maintenance, or note for ROH/POH) | Next scheduled maintenance |
| **3** | 🟠 Look at next station / yard | Possible safety defect | **TXR at the next C&W examination point** checks the vehicle during the halt; attend or sick-mark if needed | Before the train leaves the next C&W point |
| **4** | 🔴 Critical / Danger to train | Defect that can cause derailment, fire or separation | **Immediate alarm** to Divisional **Mechanical Control** + Section Controller + next station. Decision to **stop, examine, restrict speed or detach** (sick-mark) by an authorised official | **Within minutes** (target ≤ 5 min after the last vehicle passes) |

**Rules**
- A finding's severity sets the vehicle's severity (highest finding), and the vehicles set the train's severity (highest vehicle).
- Severity 4 **skips the queue**: push, SMS and control-room screen, with **acknowledgement and escalation** (TXR → SSE/C&W → Sr. DME → Control).
- AI **confidence** and **severity** are separate. A low-confidence possible critical defect still goes to review immediately.
- **Decision support only.** The authority stays with IR officials under the General & Subsidiary Rules and the C&W manuals. Every decision is recorded with name, designation and time.

---

## 7. End-to-End Flow

```mermaid
flowchart LR
  subgraph Station["MVIS Site (Edge) – RDSO spec hardware"]
    S1[Train detection<br/>axle counter / wheel sensors<br/>speed, direction, axle count] --> S2[Area-scan side cameras ×6<br/>+ line-scan between sleepers]
    S1 --> S3[Vehicle ID<br/>RFID/AIDC + OCR of coach/wagon no.]
    S2 --> S4[Edge box: vehicle split,<br/>speed correction, quality gate,<br/>quick triage]
    S3 --> S4
  end
  S4 -- "manifest + images (priority upload)" --> I[Ingestion API]
  I --> OS[(Object storage, India region<br/>immutable raw images)]
  I --> Q[[Job queue<br/>per vehicle]]
  FOIS[(FOIS / ICMS<br/>consist, next stop)] --> I
  Q --> D[Detection models<br/>per stock type & component]
  D --> V[VLM: description EN/HI<br/>+ vehicle summary]
  V --> R[Severity rules engine<br/>RDSO / IR limits]
  R --> DB[(Inspection DB)]
  R -- severity 4 --> A[Alerting: Mech Control,<br/>Section Controller, next TXR point]
  DB --> API[Backend API]
  API --> UI[Web + Android UI<br/>TXR / SSE C&W / Control]
  UI -- review verdicts --> DB
  DB -- sick-marking / maintenance entry --> CRIS[(IR maintenance apps)]
  DB -- labelled feedback --> ML[Retraining / MLOps]
  ML --> D
  OMRS[(OMRS / WILD / HAHW alerts)] --> DB
```

### Step by step
1. **Detection & identification.** Axle counters or wheel sensors wake the system and log **date/time, speed, direction and axle count** (RDSO requirement). Read **RFID tags**, **OCR the painted number** (validate the wagon check digit), and match against the **FOIS/ICMS consist**. Highlight any mismatch.
2. **Capture.** Area-scan side cameras and a line-scan underframe camera with lighting, working at **5–100 km/h**.
3. **Edge processing.** Split the stream into **vehicles and bogies**, correct for speed, check quality (blur, water, mud, exposure), compress, and build the **manifest**.
4. **Upload.** Resumable multi-part upload to **India-region** object storage. The manifest goes first, and vehicles with likely critical defects go next.
5. **AI inspection.** Pick the model set by **stock type** (ICF/LHB/CASNUB/EMU/loco). Run detectors and measurements, compare with **previous passes** of the same vehicle, have the VLM describe the findings, and let the rules engine assign severity.
6. **Bundle.** One **Inspection Bundle per vehicle** and one **Train Pass Report**.
7. **Alert.** Severity 4 goes to Mechanical Control, the Section Controller and the next C&W point. Severity 3 goes to that point's TXR queue, with the deadline set from the **train's ETA** (NTES/ICMS).
8. **Review.** The TXR or SSE confirms, adjusts, rejects or adds findings, and attaches a photo from the physical check. Confirmed defects are pushed to IR maintenance apps (sick-marking or depot attention).
9. **Learn.** Verdicts become labelled data, models are retrained, and versions are released through a fixed **golden test set of Indian stock**.

---

## 8. Data Model (core entities)

```
Zone ─< Division ─< Station(MVIS site / C&W point)
MVISSite ─< TrainPass ─< VehiclePass ─< CapturedImage
                 │             │
                 │             └─< Finding ─< Review
                 │                    └── MaintenanceEntry (sick-mark / depot attention)
                 └── Consist (FOIS/ICMS planned vs detected)
Vehicle (coach/wagon/loco master) ─< VehiclePass  (history across passes)
ModelVersion ─< Finding
User (designation, zone, division, depot) ─< Review, AlertAck
External alerts (OMRS/WILD/HAHW) ─> Vehicle
```

| Entity | Key fields |
|---|---|
| **MVISSite** | id, station code (e.g. `NDLS`), zone, division, section, km post, lat/long, line (UP/DN), camera rig config, health status |
| **TrainPass** | id, site_id, train_no (5-digit IR train number), rake id / FOIS rake ref, direction, start/end time, avg speed, **axle count**, vehicle count, consist match status, overall severity, processing status |
| **Vehicle** | vehicle_no (**11-digit wagon** / coach no.), stock type (ICF/LHB/EMU/VB/wagon/loco), type code (e.g. `BOXNHL`, `LWACCW`), bogie type (ICF/FIAT/CASNUB 22HS…), owning zone/railway, **base depot**, RFID EPC, last ROH/POH dates |
| **VehiclePass** (= Inspection Bundle) | id, train_pass_id, vehicle_id, position, orientation, coverage %, severity, AI summary (EN/HI), review status |
| **CapturedImage** | id, vehicle_pass_id, camera_id, view (left/right/under), bogie/axle index, storage URI, sha256, quality score, capture params |
| **Finding** | id, vehicle_pass_id, image_id, component, defect_type, geometry, measurement, confidence, AI severity, final severity, description, model_version_id, change vs previous pass |
| **Review** | id, finding_id, reviewer (name, designation, PF/HRMS id), verdict, new severity, remarks, field photo, timestamp, location |
| **Alert** | id, finding_id, channel, recipients, sent_at, acknowledged_by/at, escalation level |
| **MaintenanceEntry** | id, finding_id, type (sick-mark / depot attention / ROH note), depot, status, external CRIS ref |

### Upload manifest (example)
```json
{
  "site_id": "MVIS-NR-DLI-01",
  "station_code": "DLI",
  "zone": "NR",
  "division": "DLI",
  "line": "DN",
  "train_pass_id": "TP-20261206-091542-DLI-DN",
  "train_no": "12301",
  "rake_ref_fois": null,
  "captured_at": "2026-12-06T09:15:42+05:30",
  "speed_kmph": 62.4,
  "axle_count": 88,
  "consist": [
    {
      "position": 3,
      "vehicle_no": "235416",
      "type_code": "LWACCW",
      "stock_type": "LHB",
      "id_source": { "rfid_epc": "…", "ocr_text": "235416", "ocr_confidence": 0.97 },
      "images": [
        { "camera": "SIDE_L_01", "view": "left", "bogie": 1, "axle": 1,
          "uri": "s3://raw/…/v03_left_b1_a1.png", "sha256": "…", "quality": 0.93 },
        { "camera": "UNDER_LS_01", "view": "under", "bogie": null, "axle": null,
          "uri": "s3://raw/…/v03_under.tiff", "sha256": "…", "quality": 0.88 }
      ]
    }
  ],
  "rig_health": { "cameras_ok": 7, "cameras_total": 7, "lighting_ok": true, "lens_wet": false }
}
```

---

## 9. Engineer UI — Key Screens

1. **Live Board (Divisional Mechanical Control / station)**: trains approaching and just inspected at each MVIS site, with severity badges. Critical alerts pinned at the top with **Acknowledge** and escalation timers.
2. **Train Pass View**: a horizontal **rake strip** (loco → brake van/SLR), each vehicle coloured by severity. Shows coverage %, FOIS/ICMS consist mismatches and the **next C&W examination point + ETA**.
3. **Vehicle Inspection View (main screen)**
   - Deep-zoom viewer for very large line-scan images (e.g. **OpenSeadragon**).
   - AI overlays that can be toggled, by severity, with confidence scores. Side panel with component, defect, measurement, description (**English / Hindi**).
   - **Swipe comparison with the previous pass** of the same coach or wagon.
   - Actions: ✅ Confirm · ✏️ Change severity · ❌ False positive · ➕ Add missed defect · 🛠 Sick-mark / depot attention · 📷 Attach field photo.
4. **TXR Mobile Review (Android PWA)**: queue for my C&W point ordered by severity, then ETA. Works on a poor network, big buttons, Hindi/English, attach a photo from the physical check.
5. **Vehicle History**: every pass of a coach or wagon, wear trends, repeated defects, **OMRS/WILD/HAHW** alerts on the same timeline, last ROH/POH.
6. **Analytics (Zone / Division / Depot)**: defects by type, stock, depot and section; AI precision/recall per class; review times; **repeat offenders** (vehicles and depots); MVIS site uptime.
7. **Admin**: MVIS sites and rig health, users (designation, zone, division), severity rules, defect catalogue per stock type, model rollout.

### Roles (IR designations)
| Role | Can do |
|---|---|
| **TXR / C&W staff** at the next examination point | Review severity 3–4 for trains arriving at their point, record the physical check, recommend sick-marking |
| **SSE / JE (C&W)** – depot & sick line | Review all findings for the home fleet, close maintenance entries |
| **Divisional Mechanical Control** | All trains in the division, acknowledge critical alerts, coordinate with the Section Controller |
| **Sr. DME / ADME (C&W)** | Dashboards, escalations, quality audit |
| **ML / quality reviewer** | Audit verdicts, label data, approve model releases |
| **Admin** (zonal IT / vendor) | Configuration, users, sites |

---

## 10. AI / ML Design

- **Stage A – Quality gate:** blur, water droplets, mud and grease, exposure. Images that fail are *Not inspected*.
- **Stage B – Stock-type classifier & component localisation:** identify ICF / LHB-FIAT / CASNUB / EMU / loco, then detect the expected components for that type. **A missing expected component is a finding**, which is the core of the "hanging/loose/missing" class.
- **Stage C – Defect classification & measurement:** separate models per component family, with segmentation for measurements (brake-block/pad thickness, spring gaps) using camera calibration.
- **Stage D – Temporal comparison:** align with the previous pass of the same vehicle (corrects for speed differences) and score the differences. New **"hanging" parts** stand out clearly.
- **Stage E – VLM reasoning & report:** structured JSON output, English + Hindi description, vehicle summary. It may **raise** severity but never silently lower it.
- **Stage F – Rules engine:** RDSO / IR manual limits as configurable rules, so the C&W branch can change thresholds without retraining.

**Data strategy for India:** start from **pilot MVIS data** (NFR / SECR / DFCCIL, if available through RDSO or partnership), plus depot pit-line photo collection drives, synthetic defects, and augmentation for monsoon, fog, dust and night conditions. Then use **active learning** from TXR verdicts. Keep a fixed **golden test set per stock type**.

**Key metrics**
| Metric | Target (initial proposal) |
|---|---|
| Recall on critical (sev 4) classes, esp. hanging/missing parts, broken springs, missing brake blocks | ≥ 99% on the golden set |
| Precision of alerts sent to TXR | ≥ 70% → improve every quarter |
| Share of fault-free images removed before human review | ≥ 90% |
| Last vehicle passing → critical alert | ≤ 5 min |
| Capture → full train report | ≤ 15 min (and always before the next C&W point) |
| Coverage (inspected views / expected views) | ≥ 98%, gaps shown explicitly |
| Median TXR review time per finding | < 20 s |

---

## 11. Non-Functional Requirements

- **Safety & compliance:** advisory system. Full audit trail usable in **CRS / departmental inquiries**. Immutable, checksummed raw images. Retention aligned to IR rules (proposal: raw images 1–2 years, findings and reviews permanently).
- **Data residency & security:** host on a **MeitY-empanelled cloud in an India region** (or IR/RailTel infrastructure). **DPDP Act 2023** for personal data (staff details). **CERT-In** directions (incident reporting, log retention). mTLS from site to cloud, RBAC by zone/division/depot, SSO (IR HRMS / NIC SSO where possible).
- **Reliability:** the MVIS site keeps working during network outages (store and forward). Cloud 99.9%+ for ingestion and alerting. Alerting also has an **SMS fallback**.
- **Scale:** design for many sites × 100–300 trains a day × up to 600 axles per train.
- **Observability:** site rig health (frame drops, lighting, lens wet/dirty, calibration drift), pipeline stages, model versions.
- **Field usability:** Android-first PWA, works on 3G/4G, offline queue, Hindi/English, readable in sunlight.

---

## 12. Suggested Tech Stack

| Layer | Proposal |
|---|---|
| Frontend | React + TypeScript (web + installable **PWA** for Android), Vite, TanStack Query, OpenSeadragon, SVG/Konva overlays, i18n (EN/HI), Playwright tests |
| Backend API | Python **FastAPI** (close to the ML stack); REST + SSE/WebSocket for live boards |
| Queue / orchestration | RabbitMQ / Kafka / SQS; Celery or Temporal for pipeline steps |
| Storage | S3-compatible object storage with **object lock** (India region; **SeaweedFS** locally, since MinIO no longer ships public images); PostgreSQL 16 (+ JSONB); Redis |
| ML serving | PyTorch → ONNX/TensorRT; Triton on GPU workers; VLM via API (e.g. Claude, subject to data-residency approval) or a self-hosted open model in India |
| Edge box | NVIDIA Jetson / industrial GPU PC rated for heat and dust (IP65 enclosure), containerised agent, local buffer |
| Alerts | Push (FCM), **SMS gateway (India DLT-registered)**, email, control-room screen |
| Infra | Docker, Kubernetes, Terraform, OpenTelemetry + Grafana |

---

## 13. Integrations (plan now, build in stages)

- **FOIS / ICMS / NTES** (via CRIS) → consist, rake and train running data, ETA at the next C&W point.
- **IR coaching & wagon maintenance apps** (CRIS) → push sick-marking and depot attention entries, the same path OMRS alerts already use.
- **RFID / AIDC** readers at MVIS sites.
- **OMRS, WILD, HAHW** feeds → one combined health view per vehicle.
- **MVIS hardware vendors** that meet RDSO-SPN-RE-MVIS-2018 Rev.1 → publish our **manifest/API spec** as the contract.

---

## 14. Roadmap

| Phase | Scope | Outcome |
|---|---|---|
| **0 – Foundations** (2–4 wks, **mock mode**) | Repo + docker-compose dev stack, data model, manifest & inference JSON Schemas, ports/adapters with mock adapters, synthetic image generator, seed data, **train simulator** (LHB rake / BOXNHL rake) uploading through the real ingestion API | End-to-end skeleton running on dummy data, switchable to live by config |
| **1 – MVP review platform** | Ingestion, storage, queue; first detectors for **hanging/missing parts, broken springs, missing brake blocks** (CASNUB + LHB); VLM description; severity rules; Train Pass + Vehicle Inspection screens; review verdicts | Engineers can review AI findings for a rake |
| **2 – Alerts & IR workflow** | Mech Control alerting with ack and escalation; TXR mobile PWA with Hindi; review queue by ETA; maintenance entries; RBAC by zone, division and depot; audit log | Ready for a **pilot at one MVIS site** (DFCCIL or a zonal railway) |
| **3 – Intelligence** | Comparison with previous passes, wear trends, active learning, model registry, analytics | System improves with every TXR review |
| **4 – Scale & integrate** | Multiple sites and zones, edge triage, FOIS/ICMS/CRIS integrations, OMRS/WILD/HAHW fusion, RDSO vendor approval path | Ready for an IR-wide rollout |

---

## 15. Risks & Open Questions

**Risks**
- **Access to IR data and systems** (pilot images, FOIS/ICMS APIs) → partner early with RDSO, DFCCIL, CRIS or a zone, and build CSV/manual fallbacks.
- **Few examples of rare critical defects** → synthetic data, anomaly detection, comparison with previous passes.
- **Harsh Indian conditions** (monsoon, dust, fog, oil and mud on the under-gear) → quality gate and an honest *Not inspected* status.
- **Alert fatigue** → per-class thresholds and fast dismissal. ~99% of findings are low severity (NS data).
- **Mixed fleet** (ICF/LHB/EMU/VB/many wagon types) → model sets per stock type, phased coverage.
- **Procurement and approval** (RDSO vendor registration, GeM/tender rules) → plan the partnership model (software partner to RDSO-approved MVIS hardware vendors).
- **Liability** → stay advisory, with explicit sign-off by authorised IR officials.

**Open questions for you**
1. First customer: **DFCCIL** (freight, uniform CASNUB stock, a clear MVIS programme) or a **zonal railway** (mixed coaching + freight)? DFCCIL freight is the simpler first target.
2. Freight only, passenger (LHB) only, or both in the MVP?
3. Software and cloud only (partnering with MVIS hardware vendors), or our own camera rig as well?
4. Is any labelled image data available (pilot MVIS sites, depot photos)?
5. Who acts on a severity-4 alert in the target division, and how is that recorded today?
6. Hosting: our own MeitY-empanelled cloud account, or RailTel/IR infrastructure?

---

## 16. Glossary (IR terms)
- **MVIS:** Machine Vision based Inspection System (RDSO spec RDSO-SPN-RE-MVIS-2018).
- **OMRS:** Online Monitoring of Rolling Stock (acoustic bearing/wheel monitoring).
- **WILD / HAHW:** Wheel Impact Load Detector / Hot Axle box Hot Wheel detector.
- **C&W:** Carriage & Wagon (mechanical) department. **TXR:** Train Examiner. **SSE/JE:** Senior Section Engineer / Junior Engineer.
- **Rolling-in / rolling-out examination:** visual examination of a moving train by C&W staff at nominated stations.
- **BPC:** Brake Power Certificate, issued after examination. A train may not be dispatched without a valid BPC.
- **Sick-marking:** taking a defective vehicle out of service for repair at a sick line.
- **ROH / POH:** Routine Overhaul / Periodic Overhaul.
- **ICF / LHB / FIAT / CASNUB:** coach and bogie designs (ICF all-coil, LHB with FIAT bogie, CASNUB freight bogie).
- **CBC:** Centre Buffer Coupler. **BMBC:** Bogie Mounted Brake Cylinder.
- **FOIS / ICMS / NTES / CRIS:** Freight Operations Info System / Integrated Coaching Mgmt System / National Train Enquiry System / Centre for Railway Information Systems.
- **DFCCIL:** Dedicated Freight Corridor Corporation of India Ltd. **RDSO:** Research Designs & Standards Organisation. **CRS:** Commission of Railway Safety.

---

## 17. References

**Indian Railways**
- MVIS, OMRS and WILD status – [PIB, Ministry of Railways (2238772)](https://pib.gov.in/PressReleasePage.aspx?PRID=2238772), [PIB (2199365)](https://pib.gov.in/PressReleasePage.aspx?PRID=2199365), [IANS – Vaishnaw, Mar 2026](https://ianslive.in/railways-deploying-ai-based-inspection-systems-drones-other-technologies-ashwini-vaishnaw--20260312133350), [ANI, Mar 2026](https://aninews.in/news/national/general-news/indian-railways-deploys-advanced-ai-machine-learning-for-enhanced-safety-and-efficiency20260312215639/), [KNN India](https://knnindia.co.in/news/newsdetails/sectors/others/ai-ml-technologies-deployed-to-enhance-railway-safety-and-asset-monitoring-says-minister)
- IR–DFCCIL MVIS MoU – [Railway Technology](https://www.railway-technology.com/news/indian-railways-mou-dfccil-ai-ml-based-inspection-system/), [News on AIR](https://www.newsonair.gov.in/indian-railways-dfccil-to-boost-train-safety-with-ai-technology/), [Free Press Journal](https://www.freepressjournal.in/business/ai-will-now-make-trains-safer-indian-railways-to-install-machine-vision-based-inspection-system), [Indian Masterminds](https://indianmasterminds.com/feature-stories-on-bureaucrats-changemakers/ai-machine-vision-dfccil-railway-safety-177927/), [Railway Gazette](https://railwaygazette.com/technology/machine-vision-based-wagon-inspection-system-under-development/61290.article)
- **DFCCIL MVIS EoI (RDSO-SPN-RE-MVIS-2018 Rev.1, 5–100 km/h, 600 axles)** – [dfccil.com EoI PDF](https://dfccil.com/upload/EOI_for_MVIS_DFC_v6_MJUS.pdf); [RDSO site](https://rdso.indianrailways.gov.in/view_section.jsp?lang=0&id=0,4,6529,6570); [IJFMR paper on MVIS integration](https://www.ijfmr.com/papers/2025/5/59158.pdf)
- OMRS – [eGov magazine](https://egov.eletsonline.com/2023/07/online-monitoring-of-rolling-stock-omrs-for-ir/), [Railway Board OMRS-I minutes](https://indianrailways.gov.in/railwayboard/uploads/directorate/mech_engg_pu/downloads/2023/reg%20Minutes%20of%20Meeting%20held%20on%2014072023%20regarding%20OMRS-I%20systems.pdf)
- HAHW / HBD locations – [Railway Board letter](https://indianrailways.gov.in/railwayboard/uploads/directorate/mech_engg_pu/downloads/2023/reg%20Location%20of%20Hot%20Box%20Detectors%20(HBDs)%20for%20Indian%20Railways.pdf), [HAHW operationalisation](https://indianrailways.gov.in/railwayboard/uploads/directorate/mech_engg_pu/downloads/2023/reg%20Operationalization%20of%20Hot%20Axle%20Box%20Hot%20Wheel%20Detector%20System%20(HAHW.pdf); WILD – [RDSO reasoned doc](https://rdso.indianrailways.gov.in/uploads/Final%20WILD%20Reasoned%20doc.pdf)
- RFID / AIDC – [Railway Board letter 05.01.2024](https://indianrailways.gov.in/railwayboard/uploads/directorate/mech_engg_pu/downloads/2024/Board%20letter%20dated%2005%2001%202024.pdf), [eGov – RFID in IR](https://egov.eletsonline.com/2023/07/rfid-for-vehicle-identification-in-indian-railways/), [The Machinist](https://www.themachinist.in/news/6036/railways-implementing-automatic-identification-collection-rfid-project)
- Brake Power Certificate & freight examination – [Railway Board BPC circular](https://indianrailways.gov.in/railwayboard/uploads/directorate/mec_engg/downloads/Coaching/2015/Brake%20Power%20Certificate%20for%20trains%20ER_181115.pdf), [IRIMEE – pattern of freight train examination](https://rskr.irimee.in/sites/default/files/Pattern%20of%20freight%20train%20examination.pdf)
- Numbering – [Wagon numbering system in India](https://en.wikipedia.org/wiki/Wagon_numbering_system_in_India), [IRIMEE new wagon numbering scheme](https://rskr.irimee.in/sites/default/files/Wagon%20numbering%20system.pdf), [Coach numbers explained (FPJ)](https://www.freepressjournal.in/business/decoding-train-coach-numbers-how-indian-railways-uses-five-digits-for-identification), [LHB coach](https://www.wikipedia.org/wiki/LHB_coach), [IRFCA rolling stock FAQ](https://irfca.org/faq/faq-stock2.html)
- Safety statistics – [Lok Sabha AU5225](https://eparlib.sansad.in/bitstream/123456789/3010150/1/AU5225_VRab0I.pdf), [CRS Annual Report 2024-25](https://crs.gov.in/wp-content/uploads/2026/03/CRS-Annual-Report-2024-25-English.pdf), [CAG derailment audit journal](https://cag.gov.in/uploads/journal_articles/article-06a229690b67779-93785067.pdf)

**Global benchmarks**
- Duos RIP – [NVIDIA blog](https://blogs.nvidia.com/blog/duos-technologies-ai-railcar-inspection/), [13 locations](https://finance.yahoo.com/news/duos-railcar-inspection-portal-technology-120000960.html)
- Norfolk Southern – [NS launch](https://www.norfolksouthern.com/en/newsroom/news-archive/2023/norfolk-southern-launches-ai-train-inspection-technology), [Wheel Integrity System](https://norfolksouthern.com/en/newsroom/story-yard/introducing-the-wheel-integrity-system--ns--latest-safety-revolution), [Georgia Tech](https://www.news.gatech.edu/news/2024/01/19/digital-inspection-portal-uses-ai-and-machine-vision-examine-moving-trains), [Automation World](https://www.automationworld.com/factory/sensors/article/55314384/detecting-the-undetectable-how-ai-vision-prevents-catastrophic-failures)
- Wabtec / Beena Vision – [Wabtec KinetiX](https://wabteccorp.com/kinetix-inspection-technologies-overview), [acquisition](https://www.vision-systems.com/non-factory/security-surveillance-transportation/article/14275247/wabtec-to-acquire-trimbles-beena-vision-business)
- China TFDS/TEDS – [Railway Gazette on Huawei](https://www.railwaygazette.com/technology/ai-drives-development-of-huawei-rolling-stock-inspection-tool/70331.article), [Huawei TFDS](https://e.huawei.com/es/industries/railway/tfds), [arXiv 2205.12458](https://arxiv.org/pdf/2205.12458.pdf)
- JR East – [Tech Review 62](https://www.jreast.co.jp/development/tech/pdf_62/tech-62-11-14.pdf), [Tech Review 67](https://www.jreast.co.jp/development/tech/pdf_67/tech-67-101-104.pdf)
- UK – [Southeastern / Siemens](https://newsroom.southeasternrailway.co.uk/news/southeastern-to-introduce-automated-train-inspection-technology), [Rail Technology Magazine](https://www.railtechnologymagazine.com/articles/how-ai-and-sensors-are-transforming-depot-operations)
- Wayside detectors – [FRA Implementation Guide](https://railroads.dot.gov/sites/fra.dot.gov/files/fra_net/18667/Wayside%20Detector%20Implementation%20Guide.pdf), [AAR](https://www.aar.org/wayside-detectors/), [Springer 2025 review](https://link.springer.com/article/10.1007/s40534-025-00423-2)
- AI research – [SAM-based freight fault detection](https://arxiv.org/abs/2603.12624), [CogRail VLM benchmark](https://arxiv.org/html/2601.09613v1), [VLM fault diagnosis (MDPI)](https://www.mdpi.com/2079-9292/15/1/230)

> ⚠️ Vendor and press figures (accuracy, unit counts) are self-reported or from news coverage. Check MVIS/OMRS/WILD counts with the latest PIB / Railway Board releases. Defect limits, wagon/coach numbering details and examination rules must be confirmed against the **current RDSO specifications and IR maintenance manuals** before being used in production rules.
