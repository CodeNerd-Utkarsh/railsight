"""Ports (interfaces) to every external dependency. See docs/project01.md §1.1.

Domain code depends only on these protocols; `app.ports.registry` picks the mock or live
adapter for each port from configuration.
"""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class DetectedFinding:
    component: str
    defect_type: str
    geometry: dict  # {"type": "bbox", "x": 0.1, "y": 0.2, "w": 0.05, "h": 0.04} normalised 0..1
    confidence: float
    severity: int
    measurement: dict | None = None


@dataclass(frozen=True)
class InferenceResult:
    model_version: str
    findings: list[DetectedFinding] = field(default_factory=list)
    quality_ok: bool = True


class InferenceProvider(Protocol):
    async def inspect_image(self, image_uri: str, context: dict) -> InferenceResult: ...


class DescriptionProvider(Protocol):
    async def describe(self, finding: DetectedFinding, context: dict) -> dict[str, str]:
        """Return {"en": ..., "hi": ...}."""
        ...


class ConsistProvider(Protocol):
    async def planned_consist(self, train_no: str, on_date: str) -> list[dict]: ...


class TrainRunningProvider(Protocol):
    async def next_examination_point(self, train_no: str) -> dict | None:
        """Return {"station_code": ..., "eta": iso8601} or None."""
        ...


class Notifier(Protocol):
    async def send(self, channel: str, recipients: list[str], subject: str, body: str) -> None: ...


class MaintenanceSink(Protocol):
    async def push_entry(self, entry: dict) -> str:
        """Return the external reference id."""
        ...
