"""Writes the API's OpenAPI document to packages/contracts/openapi.json.

The web app generates its TypeScript types from that file (`pnpm gen:api`), and CI fails if
either the document or the generated types are out of date. Run: `make api-types`.
"""

import json
import sys

from app.contracts import CONTRACTS_DIR
from app.main import app

OUT = CONTRACTS_DIR.parent / "openapi.json"


def main() -> None:
    doc = json.dumps(app.openapi(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != doc:
            sys.exit(f"{OUT} is out of date: run `make api-types` and commit the result")
        return
    OUT.write_text(doc)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
