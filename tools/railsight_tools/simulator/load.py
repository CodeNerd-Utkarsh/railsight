"""Phase 0 load / end-to-end check (NFR-01, NFR-03, NFR-05).

Sends one simulated rake through the real API, waits for the worker to inspect every vehicle,
then checks the results against the simulator's ground truth:

  * timings: render, upload (register → last PUT → /complete), inspection
    (/complete → train status 'complete'; the NFR-01 metric)
  * integrity: no failed or missing images
  * correctness: every vehicle's severity equals the planned one; a hidden view never yields
    Fine (NFR-05); a critical anywhere makes the train critical

    uv run railsight-load --rake boxnhl600            # the 600-axle rake (NFR-03)
    uv run railsight-load --rake lhb --max-inspect-seconds 60   # NFR-01

Exits 1 if any check fails. --report writes the numbers as JSON.
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

import httpx

from .cli import send_pass
from .scenario import DEFAULT_SITE, RAKES, build_pass


def expected_train_severity(sev: list[int]) -> int:
    top = max(sev, default=0)
    return 0 if 0 in sev and top < 3 else top


async def wait_inspected(client: httpx.AsyncClient, api: str, tp_id: str, timeout: float) -> dict:
    deadline = time.perf_counter() + timeout
    while True:
        r = await client.get(f"{api}/api/v1/train-passes/{tp_id}")
        r.raise_for_status()
        body = r.json()
        if body["status"] in ("complete", "failed") or time.perf_counter() > deadline:
            return body
        await asyncio.sleep(0.5)


async def run(args: argparse.Namespace) -> int:
    site = args.site or DEFAULT_SITE[args.rake]
    t0 = time.perf_counter()
    sim = build_pass(args.rake, site, args.seed, args.train_no, defect_scale=args.defect_scale)
    render_s = time.perf_counter() - t0
    n_vehicles, n_images = len(sim.plans), len(sim.images)
    print(
        f"{sim.manifest['train_pass_id']}: {n_vehicles} vehicles, "
        f"{sim.manifest['axle_count']} axles, {n_images} images (rendered in {render_s:.1f}s)"
    )

    async with httpx.AsyncClient(timeout=120) as client:
        res = await send_pass(client, args.api, sim, concurrency=args.concurrency)
        t_done = time.perf_counter()
        detail = await wait_inspected(client, args.api, res["train_pass_id"], args.timeout)
        inspect_s = time.perf_counter() - t_done

    planned = {p.position: p for p in sim.plans}
    mismatches = [
        {
            "position": v["position"],
            "expected": planned[v["position"]].expected_severity,
            "got": v["severity"],
        }
        for v in detail["vehicles"]
        if v["severity"] != planned[v["position"]].expected_severity
    ]
    hidden_shown_fine = [
        v["position"]
        for v in detail["vehicles"]
        if any(view.condition != "clear" for view in planned[v["position"]].views.values())
        and v["severity"] == 1
    ]
    want_train = expected_train_severity([p.expected_severity for p in sim.plans])
    checks = {
        "all images verified": res["images_failed"] == 0 and res["images_missing"] == 0,
        "all vehicles inspected": detail["status"] == "complete"
        and detail["vehicles_inspected"] == n_vehicles,
        "vehicle severities match ground truth": not mismatches,
        "hidden views never Fine (NFR-05)": not hidden_shown_fine,
        "train severity correct": detail["severity"] == want_train,
        f"inspection ≤ {args.max_inspect_seconds:g}s (NFR-01)": inspect_s
        <= args.max_inspect_seconds,
    }
    report = {
        "train_pass_id": res["train_pass_id"],
        "external_ref": sim.manifest["train_pass_id"],
        "rake": args.rake,
        "vehicles": n_vehicles,
        "axles": sim.manifest["axle_count"],
        "images": n_images,
        "render_seconds": round(render_s, 2),
        "upload_seconds": res["upload_seconds"],
        "inspect_seconds": round(inspect_s, 2),
        "images_per_second_inspected": round(n_images / inspect_s, 1) if inspect_s else None,
        "train_severity": detail["severity"],
        "severity_counts": detail["severity_counts"],
        "mismatches": mismatches,
        "hidden_views_shown_fine": hidden_shown_fine,
        "checks": checks,
    }

    print(f"  upload  {res['upload_seconds']:>7.2f}s  ({n_images} images, register → /complete)")
    print(f"  inspect {inspect_s:>7.2f}s  (/complete → all {n_vehicles} vehicles inspected)")
    print(f"  severity counts {detail['severity_counts']}  train={detail['severity']}")
    for name, ok in checks.items():
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if mismatches:
        print(f"  mismatches: {mismatches[:10]}")
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=2) + "\n")
        print(f"  report → {args.report}")
    return 0 if all(checks.values()) else 1


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--rake", choices=sorted(RAKES), default="boxnhl600")
    ap.add_argument("--site")
    ap.add_argument("--train-no")
    ap.add_argument("--seed", type=int, default=int(time.time()) % 100000)
    ap.add_argument("--defect-scale", type=float, default=1.0)
    ap.add_argument("--concurrency", type=int, default=16)
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--max-inspect-seconds", type=float, default=60)
    ap.add_argument("--report")
    sys.exit(asyncio.run(run(ap.parse_args())))


if __name__ == "__main__":
    main()
