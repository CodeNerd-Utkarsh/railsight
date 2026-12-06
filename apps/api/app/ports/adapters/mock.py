"""Mock adapters: deterministic stand-ins used until cameras, models and IR systems exist."""

import json
import logging

from app.ports import DetectedFinding, InferenceResult
from app.ports.adapters.png_text import NotAPng, png_text_chunks

log = logging.getLogger("railsight.mock")


class FixtureInference:
    """Mock model: reads the ground truth embedded in each synthetic PNG (`railsight:fixture`
    text chunk, fixture.v1) from object storage. An image without ground truth (e.g. a real
    photo uploaded in mock mode) is reported as quality_ok=False, i.e. *Not inspected*."""

    model_version = "mock-fixture-v1"
    FIXTURE_KEY = "railsight:fixture"

    def __init__(self, store=None) -> None:
        self._store = store

    @property
    def store(self):
        if self._store is None:
            from app.storage import get_raw_store

            self._store = get_raw_store()
        return self._store

    async def inspect_image(self, image_uri: str, context: dict) -> InferenceResult:
        data = await self.store.read(self.store.key_from_uri(image_uri))
        try:
            raw = png_text_chunks(data).get(self.FIXTURE_KEY)
            fixture = json.loads(raw) if raw else None
        except (NotAPng, ValueError):
            fixture = None
        if not fixture:
            log.warning("no fixture ground truth in %s; marking view not inspected", image_uri)
            return InferenceResult(model_version=self.model_version, quality_ok=False)
        findings = [
            DetectedFinding(
                component=f["component"],
                defect_type=f["defect_type"],
                geometry=f["geometry"],
                confidence=f["confidence"],
                severity=f["severity"],
                measurement=f.get("measurement"),
            )
            for f in fixture.get("findings", [])
        ]
        return InferenceResult(
            model_version=self.model_version,
            findings=findings,
            quality_ok=bool(fixture.get("quality_ok", True)),
        )


# Component and defect wording for template descriptions (EN / HI).
_COMPONENTS = {
    "brake_block": ("Brake block", "ब्रेक ब्लॉक"),
    "brake_pad": ("Disc brake pad", "डिस्क ब्रेक पैड"),
    "spring": ("Primary spring", "प्राइमरी स्प्रिंग"),
    "underframe": ("Underframe", "अंडरफ्रेम"),
    "wheel": ("Wheel", "पहिये"),
    "axle_box": ("Axle box", "एक्सल बॉक्स"),
    "bogie": ("Bogie", "बोगी"),
    "damper": ("Damper", "डैम्पर"),
    "equipment_box": ("Under-slung equipment box", "अंडर-स्लंग उपकरण बॉक्स"),
    "coupler": ("Coupler", "कपलर"),
}
_DEFECTS = {
    "missing": ("missing", "गायब है"),
    "broken": ("broken", "टूटा हुआ है"),
    "hanging_part": ("has a hanging part", "के नीचे कोई पुर्ज़ा लटक रहा है"),
    "flat": ("has a flat on the tread", "की ट्रेड पर फ्लैट है"),
    "cover_bolts_missing": ("cover bolts missing", "के कवर बोल्ट गायब हैं"),
    "foreign_object": ("has a foreign object caught in it", "में बाहरी वस्तु फँसी है"),
    "worn_below_limit": ("worn below limit", "सीमा से अधिक घिसा हुआ है"),
    "oil_leak": ("leaking oil", "से तेल रिस रहा है"),
    "cover_open": ("cover open", "का कवर खुला है"),
    "crack": ("cracked", "में दरार है"),
    "thin_flange": ("flange thin", "का फ्लैंज पतला है"),
}
_SIDES = {
    "left": ("left side", "बायाँ भाग"),
    "right": ("right side", "दायाँ भाग"),
    "under": ("underside", "नीचे का भाग"),
}
_ACTIONS = {
    4: ("CRITICAL: attend before the train runs on.", "गंभीर: गाड़ी आगे चलाने से पहले ठीक करें।"),
    3: ("Examine at the next C&W point.", "अगले C&W पॉइंट पर जाँच करें।"),
    2: ("Attend at the next scheduled maintenance.", "अगले निर्धारित अनुरक्षण में ठीक करें।"),
}


class TemplateDescription:
    """Mock VLM: fixed EN/HI sentences from component, defect, location and severity."""

    async def describe(self, finding: DetectedFinding, context: dict) -> dict[str, str]:
        comp_en, comp_hi = _COMPONENTS.get(
            finding.component, (finding.component.replace("_", " ").capitalize(), finding.component)
        )
        def_en, def_hi = _DEFECTS.get(
            finding.defect_type, (finding.defect_type.replace("_", " "), finding.defect_type)
        )
        side_en, side_hi = _SIDES.get(context.get("view", ""), ("", ""))
        bogie = context.get("bogie")
        where_en = ", ".join(x for x in (side_en, f"bogie {bogie}" if bogie else "") if x)
        where_hi = ", ".join(x for x in (side_hi, f"बोगी {bogie}" if bogie else "") if x)
        act_en, act_hi = _ACTIONS.get(int(context.get("severity", finding.severity)), ("", ""))
        en = f"{comp_en} {def_en}" + (f" ({where_en})" if where_en else "") + "."
        hi = f"{comp_hi} {def_hi}" + (f" ({where_hi})" if where_hi else "") + "।"
        return {"en": f"{en} {act_en}".strip(), "hi": f"{hi} {act_hi}".strip()}


class SeedConsist:
    async def planned_consist(self, train_no: str, on_date: str) -> list[dict]:
        return []


class TimetableTrainRunning:
    async def next_examination_point(self, train_no: str) -> dict | None:
        return None


class ConsoleNotifier:
    async def send(self, channel: str, recipients: list[str], subject: str, body: str) -> None:
        log.warning("[MOCK NOTIFY %s] to=%s subject=%s", channel, recipients, subject)


class LocalMaintenanceSink:
    async def push_entry(self, entry: dict) -> str:
        return f"MOCK-ME-{entry.get('finding_id', 'unknown')}"
