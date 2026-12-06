"""Mock adapters: deterministic stand-ins used until cameras, models and IR systems exist."""

import logging

from app.ports import DetectedFinding, InferenceResult

log = logging.getLogger("railsight.mock")


class FixtureInference:
    """Returns ground-truth findings that ship with seed/simulated images (context['fixture'])."""

    model_version = "mock-fixture-v1"

    async def inspect_image(self, image_uri: str, context: dict) -> InferenceResult:
        fixture = context.get("fixture", {})
        findings = [DetectedFinding(**f) for f in fixture.get("findings", [])]
        return InferenceResult(
            model_version=self.model_version,
            findings=findings,
            quality_ok=fixture.get("quality_ok", True),
        )


class TemplateDescription:
    async def describe(self, finding: DetectedFinding, context: dict) -> dict[str, str]:
        where = context.get("location", "")
        en = f"{finding.defect_type.replace('_', ' ').capitalize()} on {finding.component} {where}".strip()
        hi = f"{finding.component} पर दोष: {finding.defect_type} {where}".strip()
        return {"en": en, "hi": hi}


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
