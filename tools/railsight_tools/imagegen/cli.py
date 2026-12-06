"""Preview gallery: renders every defect for each stock type into a folder for eyeballing.

uv run railsight-imagegen --out ./preview
"""

import argparse
import json
from pathlib import Path

from .catalog import ALL_VIEWS, DEFECTS
from .render import render_view


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    index = []
    for stock in ("LHB", "WAGON"):
        for view in ALL_VIEWS:
            for cond in ("clear",) if view != "SIDE_L_B1" else ("clear", "wet_lens", "mud"):
                res = render_view(stock, view, [], cond, args.seed, "235416", "2026-12-06 09:15:42")
                name = f"{stock}_{view}_ok_{cond}.png"
                (args.out / name).write_bytes(res.png)
                index.append({"file": name, "findings": res.findings})
        for key, spec in DEFECTS.items():
            if stock not in spec.stock:
                continue
            view = spec.views[0] if spec.views[0] != "SIDE_L_B1" else "SIDE_L_B2"
            res = render_view(
                stock, view, [key], "clear", args.seed, "235416", "2026-12-06 09:15:42"
            )
            name = f"{stock}_{view}_{key}.png"
            (args.out / name).write_bytes(res.png)
            index.append({"file": name, "findings": res.findings})
    (args.out / "index.json").write_text(json.dumps(index, indent=2))
    print(f"wrote {len(index)} images to {args.out}")


if __name__ == "__main__":
    main()
