"""Loads the versioned JSON Schemas in packages/contracts (single source of truth)."""

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

CONTRACTS_DIR = Path(__file__).resolve().parents[3] / "packages" / "contracts" / "schemas"


@lru_cache
def validator(name: str) -> Draft202012Validator:
    schema = json.loads((CONTRACTS_DIR / f"{name}.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validation_errors(name: str, document: object) -> list[dict]:
    errors = sorted(validator(name).iter_errors(document), key=lambda e: list(e.absolute_path))
    return [
        {"path": "/".join(str(p) for p in e.absolute_path) or "(root)", "message": e.message}
        for e in errors
    ]
