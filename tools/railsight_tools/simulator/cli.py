"""Train simulator: a mock MVIS site sending train passes through the real ingestion API.

uv run railsight-sim --rake lhb
uv run railsight-sim --rake boxnhl --count 3 --rate 10 --seed 7
"""

import argparse
import asyncio
import collections
import sys
import time

import httpx

from .scenario import DEFAULT_SITE, RAKES, SimulatedPass, build_pass

SEV_LABEL = {0: "not inspected", 1: "fine", 2: "maintenance", 3: "inspect next stn", 4: "CRITICAL"}


async def send_pass(
    client: httpx.AsyncClient, api: str, sim: SimulatedPass, concurrency: int = 16
) -> dict:
    t0 = time.perf_counter()
    r = await client.post(f"{api}/api/v1/ingest/train-passes", json=sim.manifest)
    if r.status_code not in (200, 201):
        raise SystemExit(f"register failed {r.status_code}: {r.text[:500]}")
    reg = r.json()

    sem = asyncio.Semaphore(concurrency)

    async def upload(slot: dict) -> None:
        data = sim.images[(slot["position"], slot["file_name"])]
        async with sem:
            u = await client.put(
                slot["url"], content=data, headers={"Content-Type": slot["content_type"]}
            )
            u.raise_for_status()

    await asyncio.gather(*(upload(s) for s in reg["uploads"]))
    t_up = time.perf_counter()
    c = await client.post(f"{api}/api/v1/ingest/train-passes/{reg['train_pass_id']}/complete")
    c.raise_for_status()
    done = c.json()
    done["upload_seconds"] = round(t_up - t0, 2)
    done["uploaded"] = len(reg["uploads"])
    done["created"] = reg["created"]
    return done


def summarise(sim: SimulatedPass) -> str:
    counts = collections.Counter(p.expected_severity for p in sim.plans)
    lines = [
        f"  vehicles: {len(sim.plans)}  axles: {sim.manifest['axle_count']}  "
        f"images: {len(sim.images)}"
    ]
    lines.append("  expected: " + ", ".join(f"{SEV_LABEL[s]}={counts[s]}" for s in sorted(counts)))
    for p in sim.plans:
        defects = [f"{cam}:{d}" for cam, v in p.views.items() for d in v.defects]
        hidden = [f"{cam}:{v.condition}" for cam, v in p.views.items() if v.condition != "clear"]
        if defects or hidden:
            lines.append(
                f"   #{p.position:02d} {p.vehicle['vehicle_no']:>11} "
                f"[{SEV_LABEL[p.expected_severity]}] {' '.join(defects + hidden)}"
            )
    return "\n".join(lines)


async def run(args: argparse.Namespace) -> int:
    site = args.site or DEFAULT_SITE[args.rake]
    async with httpx.AsyncClient(timeout=60) as client:
        for n in range(args.count):
            t0 = time.perf_counter()
            sim = build_pass(
                args.rake,
                site,
                args.seed,
                args.train_no,
                defect_scale=args.defect_scale,
                ensure_critical=not args.no_critical,
                sequence=n,
            )
            render_s = time.perf_counter() - t0
            print(
                f"[{n + 1}/{args.count}] {sim.manifest['train_pass_id']} "
                f"train {sim.manifest['train_no'] or '—'} @ {site} "
                f"(rendered in {render_s:.1f}s)"
            )
            print(summarise(sim))
            res = await send_pass(client, args.api, sim)
            print(
                f"  → {res['status']}: verified={res['images_verified']} "
                f"failed={res['images_failed']} missing={res['images_missing']} "
                f"jobs={res['jobs_enqueued']} upload={res['upload_seconds']}s"
            )
            if n + 1 < args.count:
                await asyncio.sleep(args.rate)
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--rake", choices=sorted(RAKES), default="lhb")
    ap.add_argument("--site", help="MVIS site id (default depends on rake)")
    ap.add_argument("--train-no")
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--rate", type=float, default=5.0, help="seconds between trains")
    ap.add_argument("--seed", type=int, default=int(time.time()) % 100000)
    ap.add_argument(
        "--defect-scale",
        type=float,
        default=1.0,
        help="multiply defect probabilities (e.g. 3 for a busy demo)",
    )
    ap.add_argument(
        "--no-critical",
        action="store_true",
        help="do not force at least one critical defect per train",
    )
    sys.exit(asyncio.run(run(ap.parse_args())))


if __name__ == "__main__":
    main()
