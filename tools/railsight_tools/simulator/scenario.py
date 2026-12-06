"""Builds a simulated train pass: which vehicle gets which defect, on which camera, in what
weather, plus the MVIS manifest (manifest.v1) and the rendered image bytes.

Severity mix defaults follow real-world experience (most vehicles fine, critical defects
rare; cf. Norfolk Southern: ~99% of findings are low-level). See docs/project01.md §3.
"""

import hashlib
import json
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from railsight_tools.imagegen.catalog import ALL_VIEWS, DEFECTS, defects_for
from railsight_tools.imagegen.render import render_view

REPO_ROOT = Path(__file__).resolve().parents[3]
RAKES_DIR = REPO_ROOT / "packages" / "mock-data" / "rakes"
IST = timezone(timedelta(hours=5, minutes=30))

RAKES = {
    "lhb": "lhb-raj-01.json",
    "boxnhl": "boxnhl-01.json",
    "boxnhl600": "boxnhl-lh-600.json",  # 600 axles, for the load test (NFR-03)
}
DEFAULT_SITE = {"lhb": "MVIS-NR-DLI-01", "boxnhl": "MVIS-DFC-W-01", "boxnhl600": "MVIS-DFC-W-01"}

# Probability per vehicle (before --defect-scale).
P_CRITICAL, P_SEV3, P_SEV2, P_NOT_INSPECTED = 0.015, 0.05, 0.12, 0.015
P_RFID_MISSING, P_OCR_MISREAD = 0.03, 0.02


@dataclass
class ViewPlan:
    camera: str
    defects: list[str] = field(default_factory=list)
    condition: str = "clear"


@dataclass
class VehiclePlan:
    position: int
    vehicle: dict
    views: dict[str, ViewPlan]

    @property
    def stock_type(self) -> str:
        return self.vehicle["stock_type"]

    @property
    def expected_severity(self) -> int:
        sev = [
            DEFECTS[d].severity
            for v in self.views.values()
            for d in v.defects
            if v.condition == "clear"
        ]
        hidden = any(v.condition != "clear" for v in self.views.values())
        top = max(sev, default=1)
        return 0 if hidden and top < 3 else top


def load_rake(name: str) -> dict:
    return json.loads((RAKES_DIR / RAKES[name]).read_text())


def _render_stock(stock_type: str) -> str:
    return "LHB" if stock_type == "LHB" else ("LOCO" if stock_type == "LOCO" else "WAGON")


def _add_defect(plan: VehiclePlan, severity: int, rng: random.Random) -> bool:
    stock = _render_stock(plan.stock_type)
    options = [
        (cam, d) for cam in ALL_VIEWS for d in defects_for(stock, cam) if d.severity == severity
    ]
    if not options:
        return False
    cam, spec = rng.choice(options)
    if spec.key not in plan.views[cam].defects:
        plan.views[cam].defects.append(spec.key)
    return True


def plan_train(
    rake: dict, seed: int, defect_scale: float = 1.0, ensure_critical: bool = True
) -> list[VehiclePlan]:
    rng = random.Random(seed)
    plans = []
    for v in rake["stock"]:
        plan = VehiclePlan(v["position"], v, {c: ViewPlan(c) for c in ALL_VIEWS})
        u = rng.random() / max(defect_scale, 1e-6)
        if u < P_CRITICAL:
            _add_defect(plan, 4, rng)
        elif u < P_CRITICAL + P_SEV3:
            _add_defect(plan, 3, rng)
        elif u < P_CRITICAL + P_SEV3 + P_SEV2:
            _add_defect(plan, 2, rng)
        if rng.random() < P_NOT_INSPECTED:
            plan.views[rng.choice(ALL_VIEWS)].condition = rng.choice(["wet_lens", "mud"])
        plans.append(plan)

    if ensure_critical and not any(p.expected_severity == 4 for p in plans):
        candidates = [p for p in plans if p.stock_type != "LOCO"] or plans
        target = rng.choice(candidates)
        for vp in target.views.values():
            vp.condition = "clear"
        _add_defect(target, 4, rng)
    return plans


def _ocr_text(vehicle_no: str, rng: random.Random) -> str:
    digits = list(vehicle_no)
    if rng.random() < P_OCR_MISREAD:
        i = rng.randrange(len(digits))
        digits[i] = str((int(digits[i]) + rng.randint(1, 9)) % 10)
    s = "".join(digits)
    return f"{s[:2]} {s[2:4]} {s[4:6]} {s[6:10]} {s[10:]}" if len(s) == 11 else s


@dataclass
class SimulatedPass:
    manifest: dict
    images: dict[tuple[int, str], bytes]  # (position, file_name) → PNG bytes
    plans: list[VehiclePlan]


def build_pass(
    rake_name: str,
    site_id: str,
    seed: int,
    train_no: str | None = None,
    captured_at: datetime | None = None,
    defect_scale: float = 1.0,
    ensure_critical: bool = True,
    sequence: int = 0,
) -> SimulatedPass:
    rake = load_rake(rake_name)
    rng = random.Random(f"pass:{seed}:{sequence}")
    when = (captured_at or datetime.now(IST)).astimezone(IST).replace(microsecond=0)
    plans = plan_train(rake, seed * 1000 + sequence, defect_scale, ensure_critical)
    station = site_id.split("-")[2] if site_id.count("-") >= 3 else "SIM"

    consist, images, axles = [], {}, 0
    for p in plans:
        v = p.vehicle
        axles += 6 if p.stock_type == "LOCO" else 4
        entry_images = []
        for cam, view in p.views.items():
            res = render_view(
                _render_stock(p.stock_type),
                cam,
                view.defects,
                view.condition,
                seed=seed * 1000 + sequence * 100 + p.position,
                label=v["vehicle_no"],
                timestamp=when.strftime("%Y-%m-%d %H:%M:%S IST"),
            )
            file_name = f"v{p.position:03d}_{cam}.png"
            images[(p.position, file_name)] = res.png
            entry_images.append(
                {
                    "camera": cam,
                    "view": "under"
                    if cam.startswith("UNDER")
                    else ("left" if "_L_" in cam else "right"),
                    "bogie": int(cam[-1]) if cam[-2:-1] == "B" else None,
                    "axle": None,
                    "file_name": file_name,
                    "content_type": "image/png",
                    "sha256": hashlib.sha256(res.png).hexdigest(),
                    "quality": res.fixture["quality"],
                }
            )
        consist.append(
            {
                "position": p.position,
                "vehicle_no": v["vehicle_no"],
                "type_code": v.get("type_code"),
                "stock_type": v["stock_type"],
                "id_source": {
                    "rfid_epc": None if rng.random() < P_RFID_MISSING else v.get("rfid_epc"),
                    "ocr_text": _ocr_text(v["vehicle_no"], rng),
                    "ocr_confidence": round(rng.uniform(0.82, 0.99), 3),
                },
                "images": entry_images,
            }
        )

    manifest = {
        "schema_version": "1",
        "site_id": site_id,
        "station_code": station,
        "line": rng.choice(["UP", "DN"]),
        "train_pass_id": f"TP-{when:%Y%m%d-%H%M%S}-{station}-S{seed}-{sequence}",
        "train_no": train_no if train_no is not None else rake.get("default_train_no"),
        "captured_at": when.isoformat(),
        "speed_kmph": round(rng.uniform(35, 85), 1),
        "axle_count": axles,
        "data_origin": "mock",
        "consist": consist,
        "rig_health": {
            "cameras_ok": len(ALL_VIEWS),
            "cameras_total": len(ALL_VIEWS),
            "lighting_ok": True,
            "lens_wet": False,
        },
    }
    return SimulatedPass(manifest, images, plans)
