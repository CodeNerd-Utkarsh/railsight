"""Procedural renders of wayside MVIS views with exact ground truth.

Line-art style (not photo-real): enough to make the UI, overlays and review loop meaningful
without licensing issues. Each PNG embeds its ground truth as a `railsight:fixture` text chunk
(fixture.v1), which mock inference reads back from object storage. No side channel to the DB.
"""

import io
import json
import math
import random
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from PIL.PngImagePlugin import PngInfo

from .catalog import DEFECTS, SIDE_VIEWS, UNDER_VIEWS

GENERATOR_VERSION = "imagegen-0.1"
FIXTURE_KEY = "railsight:fixture"
SIDE_SIZE = (1600, 800)
UNDER_SIZE = (2400, 600)

BG = (34, 38, 46)
STEEL = (92, 100, 112)
STEEL_DARK = (62, 68, 78)
STEEL_LIGHT = (150, 158, 170)
SPRING = (176, 128, 64)
RAIL = (170, 170, 175)
BRAKE = (120, 84, 60)
OIL = (18, 14, 10)


@dataclass
class Box:
    x0: float
    y0: float
    x1: float
    y1: float

    def pad(self, p: float) -> "Box":
        return Box(self.x0 - p, self.y0 - p, self.x1 + p, self.y1 + p)


@dataclass
class RenderResult:
    png: bytes
    width: int
    height: int
    fixture: dict
    findings: list[dict] = field(default_factory=list)


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # very old Pillow
        return ImageFont.load_default()


def _coil(
    d: ImageDraw.ImageDraw,
    cx: float,
    y0: float,
    y1: float,
    w: float,
    turns: int,
    colour=SPRING,
    width=7,
    gap: tuple[float, float] | None = None,
) -> None:
    """Zig-zag coil spring between y0 (top) and y1 (bottom). `gap` = (from, to) fraction removed."""
    pts = []
    n = turns * 2
    for i in range(n + 1):
        t = i / n
        x = cx + (w / 2 if i % 2 else -w / 2)
        pts.append((x, y0 + (y1 - y0) * t, t))
    for (xa, ya, ta), (xb, yb, tb) in zip(pts, pts[1:], strict=False):
        if gap and gap[0] <= (ta + tb) / 2 <= gap[1]:
            continue
        d.line([(xa, ya), (xb, yb)], fill=colour, width=width)


def _wheel(
    d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, flat: bool, rng: random.Random
) -> Box | None:
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=STEEL_DARK, outline=STEEL_LIGHT, width=6)
    d.ellipse([cx - r * 0.82, cy - r * 0.82, cx + r * 0.82, cy + r * 0.82], outline=STEEL, width=4)
    d.ellipse(
        [cx - r * 0.25, cy - r * 0.25, cx + r * 0.25, cy + r * 0.25],
        fill=STEEL,
        outline=STEEL_LIGHT,
        width=3,
    )
    for k in range(6):
        a = math.pi * k / 3 + rng.random() * 0.2
        d.line(
            [
                (cx + r * 0.27 * math.cos(a), cy + r * 0.27 * math.sin(a)),
                (cx + r * 0.8 * math.cos(a), cy + r * 0.8 * math.sin(a)),
            ],
            fill=STEEL,
            width=3,
        )
    if not flat:
        return None
    # A flat: chord cut across the tread at the lower-front quadrant.
    a = math.radians(rng.uniform(25, 60))
    half = math.radians(14)
    p1 = (cx + r * math.cos(a - half), cy + r * math.sin(a - half))
    p2 = (cx + r * math.cos(a + half), cy + r * math.sin(a + half))
    outer1 = (cx + (r + 12) * math.cos(a - half), cy + (r + 12) * math.sin(a - half))
    outer2 = (cx + (r + 12) * math.cos(a + half), cy + (r + 12) * math.sin(a + half))
    d.polygon([p1, outer1, outer2, p2], fill=BG)
    d.line([p1, p2], fill=(210, 210, 215), width=5)
    xs, ys = zip(p1, p2, outer1, outer2, strict=False)
    return Box(min(xs), min(ys), max(xs), max(ys)).pad(18)


def _axle_box(d: ImageDraw.ImageDraw, cx: float, cy: float, bolts_missing: bool) -> Box:
    b = Box(cx - 48, cy - 42, cx + 48, cy + 42)
    d.rounded_rectangle(
        [b.x0, b.y0, b.x1, b.y1], radius=10, fill=STEEL, outline=STEEL_LIGHT, width=4
    )
    bolts = [(cx - 30, cy - 26), (cx + 30, cy - 26), (cx - 30, cy + 26), (cx + 30, cy + 26)]
    for i, (bx, by) in enumerate(bolts):
        if bolts_missing and i in (1, 2):
            d.ellipse([bx - 7, by - 7, bx + 7, by + 7], fill=(20, 20, 22))  # empty hole
        else:
            d.ellipse([bx - 7, by - 7, bx + 7, by + 7], fill=STEEL_LIGHT)
    return b.pad(10)


def _stencil_and_hud(img: Image.Image, label: str, camera: str, timestamp: str) -> None:
    d = ImageDraw.Draw(img)
    d.text((24, 18), f"{camera}  {timestamp}", fill=(220, 230, 120), font=_font(22))
    d.text((24, 48), "RAILSIGHT SYNTHETIC · NOT A REAL IMAGE", fill=(200, 120, 120), font=_font(16))
    if label:
        d.text((img.width - 360, 60), label, fill=(235, 235, 235), font=_font(40))


def render_side(
    stock: str, camera: str, defects: list[str], rng: random.Random
) -> tuple[Image.Image, list[dict]]:
    W, H = SIDE_SIZE
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    found: list[tuple[str, Box]] = []

    # ballast + rail
    for _ in range(900):
        x, y = rng.uniform(0, W), rng.uniform(730, H)
        g = rng.randint(55, 95)
        d.ellipse([x, y, x + rng.uniform(3, 9), y + rng.uniform(2, 6)], fill=(g, g, g - 6))
    d.rectangle([0, 752, W, 772], fill=RAIL)
    # body skirt / solebar
    body_col = (70, 92, 140) if stock == "LHB" else (98, 72, 54)
    d.rectangle([0, 70, W, 200], fill=body_col)
    d.rectangle([0, 200, W, 232], fill=STEEL_DARK)

    wheel_r = 132 if stock != "LOCO" else 140
    wy = 752 - wheel_r
    wheels_x = (470, 1130)

    # bogie frame
    frame = Box(260, 430, 1340, 500)
    d.rounded_rectangle(
        [frame.x0, frame.y0, frame.x1, frame.y1],
        radius=24,
        fill=STEEL,
        outline=STEEL_LIGHT,
        width=4,
    )

    # secondary suspension
    if stock == "LHB":
        for sx in (720, 880):
            _coil(d, sx, 236, 428, 90, 6, width=9)
        dmp = Box(1000, 250, 1040, 425)
        d.rounded_rectangle(
            [dmp.x0, dmp.y0, dmp.x1, dmp.y1],
            radius=12,
            fill=STEEL_DARK,
            outline=STEEL_LIGHT,
            width=3,
        )
        if "damper_oil_leak" in defects:
            for _ in range(40):
                x = rng.uniform(990, 1050)
                y = rng.uniform(320, 470)
                d.ellipse([x, y, x + rng.uniform(4, 12), y + rng.uniform(8, 26)], fill=OIL)
            found.append(("damper_oil_leak", Box(980, 300, 1060, 480)))
    else:
        bol = Box(640, 300, 960, 430)
        d.rectangle([bol.x0, bol.y0, bol.x1, bol.y1], fill=STEEL_DARK, outline=STEEL_LIGHT, width=3)
        for sx in (680, 760, 840, 920):
            _coil(d, sx, 304, 426, 40, 5, width=6)

    for i, wx in enumerate(wheels_x):
        flat = "wheel_flat" in defects and i == 0
        if (b := _wheel(d, wx, wy, wheel_r, flat, rng)) is not None:
            found.append(("wheel_flat", b))
        # primary spring between axle box and frame
        broken = "spring_broken" in defects and i == 1
        _coil(d, wx, 503, wy - 44, 96, 4, width=10, gap=(0.3, 0.75) if broken else None)
        if broken:
            # displaced fragment hanging outside the spring nest
            d.line([(wx + 52, wy - 92), (wx + 92, wy - 58)], fill=SPRING, width=10)
            d.line([(wx + 92, wy - 58), (wx + 70, wy - 40)], fill=SPRING, width=10)
            found.append(("spring_broken", Box(wx - 64, 498, wx + 104, wy - 34)))
        bb = _axle_box(d, wx, wy, "axle_box_bolts_missing" in defects and i == 0)
        if "axle_box_bolts_missing" in defects and i == 0:
            found.append(("axle_box_bolts_missing", bb))

        inner = 1 if i == 0 else -1  # brake gear sits on the bogie-centre side of each wheel
        if stock == "LHB":
            cal = Box(wx + inner * 190 - 30, wy - 40, wx + inner * 190 + 30, wy + 40)
            d.rounded_rectangle(
                [cal.x0, cal.y0, cal.x1, cal.y1],
                radius=8,
                fill=STEEL_DARK,
                outline=STEEL_LIGHT,
                width=3,
            )
            if not ("brake_pad_missing" in defects and i == 1):
                d.rectangle([cal.x0 + 8, cal.y0 + 10, cal.x1 - 8, cal.y1 - 10], fill=BRAKE)
            else:
                found.append(("brake_pad_missing", cal.pad(14)))
        else:
            bx = wx + inner * (wheel_r + 14)
            worn = "brake_block_worn" in defects and i == 0
            missing = "brake_block_missing" in defects and i == 1
            thick = 10 if worn else 26
            blk = Box(
                bx - thick / 2 if inner > 0 else bx - thick / 2, wy - 70, bx + thick / 2, wy + 70
            )
            d.line([(bx, 500), (bx, wy - 70)], fill=STEEL_LIGHT, width=6)  # hanger
            if not missing:
                d.rounded_rectangle(
                    [blk.x0, blk.y0, blk.x1, blk.y1],
                    radius=4,
                    fill=BRAKE,
                    outline=(160, 120, 90),
                    width=2,
                )
            if worn:
                found.append(("brake_block_worn", blk.pad(16)))
            if missing:
                found.append(("brake_block_missing", Box(bx - 30, wy - 80, bx + 30, wy + 80)))

    if "hanging_part" in defects:
        x0 = rng.uniform(560, 1000)
        pts = [(x0, 500), (x0 + 40, 600), (x0 + 10, 690), (x0 + 60, 735)]
        d.line(pts, fill=(200, 200, 90), width=6, joint="curve")
        d.rectangle([x0 + 45, 720, x0 + 85, 745], fill=(200, 200, 90))
        found.append(("hanging_part", Box(x0 - 20, 495, x0 + 100, 750)))

    findings = _findings(found, W, H, rng)
    return img, findings


def render_under(
    stock: str, camera: str, defects: list[str], rng: random.Random
) -> tuple[Image.Image, list[dict]]:
    W, H = UNDER_SIZE
    img = Image.new("RGB", (W, H), (28, 30, 34))
    d = ImageDraw.Draw(img)
    found: list[tuple[str, Box]] = []

    # sleepers seen from below the vehicle (line-scan stitch)
    for x in range(0, W, 120):
        d.rectangle([x, 0, x + 40, H], fill=(48, 46, 44))
    # longitudinal underframe members
    d.rectangle([0, 80, W, 120], fill=STEEL_DARK)
    d.rectangle([0, 480, W, 520], fill=STEEL_DARK)
    for x in range(150, W, 260):
        d.rectangle([x, 80, x + 24, 520], fill=STEEL)
    # bogies at both ends: wheelsets from below
    for bx in (220, W - 520):
        d.rectangle([bx, 130, bx + 300, 470], outline=STEEL_LIGHT, width=5)
        for ax in (bx + 50, bx + 250):
            d.rectangle([ax - 10, 120, ax + 10, 480], fill=STEEL_LIGHT)
            d.rectangle([ax - 30, 120, ax + 30, 150], fill=STEEL_DARK)
            d.rectangle([ax - 30, 450, ax + 30, 480], fill=STEEL_DARK)
        d.rectangle(
            [bx + 130, 140, bx + 170, 460], fill=BRAKE if stock != "LHB" else STEEL
        )  # brake beam
    # under-slung equipment (coaches)
    if stock == "LHB":
        boxes = [Box(700, 170, 1000, 430), Box(1150, 190, 1400, 410), Box(1500, 170, 1750, 430)]
        for i, b in enumerate(boxes):
            d.rectangle([b.x0, b.y0, b.x1, b.y1], fill=(84, 90, 100), outline=STEEL_LIGHT, width=4)
            if "equipment_box_open" in defects and i == 1:
                d.rectangle([b.x0 + 12, b.y0 + 12, b.x1 - 12, b.y1 - 12], fill=(10, 10, 12))
                d.polygon(
                    [(b.x1, b.y0), (b.x1 + 120, b.y0 - 40), (b.x1 + 120, b.y1 - 40), (b.x1, b.y1)],
                    fill=(110, 116, 126),
                    outline=STEEL_LIGHT,
                )
                found.append(("equipment_box_open", Box(b.x0, b.y0 - 45, b.x1 + 125, b.y1).pad(10)))
    if "foreign_object" in defects:
        cx, cy = rng.uniform(260, 480), rng.uniform(200, 400)
        poly = [
            (
                cx + 70 * math.cos(a) * rng.uniform(0.6, 1.2),
                cy + 50 * math.sin(a) * rng.uniform(0.6, 1.2),
            )
            for a in [k * math.pi / 5 for k in range(10)]
        ]
        d.polygon(poly, fill=(96, 74, 40), outline=(140, 110, 60))
        xs, ys = zip(*poly, strict=False)
        found.append(("foreign_object", Box(min(xs), min(ys), max(xs), max(ys)).pad(14)))
    if "hanging_part" in defects:
        x0 = rng.uniform(1000, 1600)
        d.line(
            [(x0, 120), (x0 + 60, 260), (x0 + 20, 380), (x0 + 90, 470)],
            fill=(200, 200, 90),
            width=7,
            joint="curve",
        )
        found.append(("hanging_part", Box(x0 - 20, 110, x0 + 110, 480)))

    findings = _findings(found, W, H, rng)
    return img, findings


def _findings(found: list[tuple[str, Box]], W: int, H: int, rng: random.Random) -> list[dict]:
    out = []
    for key, b in found:
        spec = DEFECTS[key]
        x0, y0 = max(0.0, b.x0), max(0.0, b.y0)
        x1, y1 = min(float(W), b.x1), min(float(H), b.y1)
        out.append(
            {
                "component": spec.component,
                "defect_type": spec.defect_type,
                "geometry": {
                    "type": "bbox",
                    "x": round(x0 / W, 4),
                    "y": round(y0 / H, 4),
                    "w": round((x1 - x0) / W, 4),
                    "h": round((y1 - y0) / H, 4),
                },
                "confidence": round(rng.uniform(0.82, 0.99), 3),
                "severity": spec.severity,
            }
        )
    return out


def _apply_condition(
    img: Image.Image, condition: str, rng: random.Random
) -> tuple[Image.Image, float]:
    if condition == "clear":
        return img, round(rng.uniform(0.88, 0.98), 3)
    if condition == "wet_lens":
        img = img.filter(ImageFilter.GaussianBlur(6))
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        for _ in range(140):
            x, y, r = rng.uniform(0, img.width), rng.uniform(0, img.height), rng.uniform(6, 34)
            od.ellipse(
                [x - r, y - r, x + r, y + r], fill=(200, 210, 230, 70), outline=(240, 240, 255, 110)
            )
        return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB"), round(
            rng.uniform(0.18, 0.35), 3
        )
    if condition == "mud":
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        for _ in range(60):
            x, y = rng.uniform(0, img.width), rng.uniform(0, img.height)
            rx, ry = rng.uniform(60, 260), rng.uniform(40, 160)
            od.ellipse([x - rx, y - ry, x + rx, y + ry], fill=(84, 62, 36, 200))
        return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB"), round(
            rng.uniform(0.2, 0.4), 3
        )
    raise ValueError(f"unknown condition {condition!r}")


def render_view(
    stock_type: str,
    camera: str,
    defects: list[str] | None = None,
    condition: str = "clear",
    seed: int = 0,
    label: str = "",
    timestamp: str = "",
) -> RenderResult:
    """Render one camera view of one vehicle.

    stock_type: LHB | WAGON | LOCO (others render like WAGON). camera: one of catalog.ALL_VIEWS.
    """
    defects = list(defects or [])
    unknown = [k for k in defects if k not in DEFECTS]
    if unknown:
        raise ValueError(f"unknown defects {unknown}")
    rng = random.Random(f"{seed}:{stock_type}:{camera}:{','.join(sorted(defects))}:{condition}")
    if camera in SIDE_VIEWS:
        img, findings = render_side(stock_type, camera, defects, rng)
    elif camera in UNDER_VIEWS:
        img, findings = render_under(stock_type, camera, defects, rng)
    else:
        raise ValueError(f"unknown camera {camera!r}")
    _stencil_and_hud(img, label if camera in SIDE_VIEWS else "", camera, timestamp)
    img, quality = _apply_condition(img, condition, rng)
    quality_ok = condition == "clear"

    fixture = {
        "schema_version": "1",
        "quality_ok": quality_ok,
        "quality": quality,
        # An unusable image yields no findings: defects behind mud are *not inspected*, not "fine".
        "findings": findings if quality_ok else [],
        "generator": {"version": GENERATOR_VERSION, "seed": seed, "condition": condition},
    }
    meta = PngInfo()
    meta.add_text(FIXTURE_KEY, json.dumps(fixture, separators=(",", ":")))
    buf = io.BytesIO()
    img.save(buf, format="PNG", pnginfo=meta, optimize=True)
    return RenderResult(buf.getvalue(), img.width, img.height, fixture, fixture["findings"])


def read_fixture(png: bytes) -> dict | None:
    """Inverse of render_view's embedding; used by tests (the API has its own reader)."""
    with Image.open(io.BytesIO(png)) as im:
        raw = im.info.get(FIXTURE_KEY) or getattr(im, "text", {}).get(FIXTURE_KEY)
    return json.loads(raw) if raw else None
