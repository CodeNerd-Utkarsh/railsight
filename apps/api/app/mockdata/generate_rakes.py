"""Generate the synthetic rake definitions in packages/mock-data/rakes (reproducible).

All vehicle numbers are synthetic but follow IR formats (valid wagon check digits).
Run: uv run python -m app.mockdata.generate_rakes
"""

import hashlib
import json
import random
from pathlib import Path

from app.domain.vehicle_numbers import make_wagon_number, parse_vehicle_number

OUT = Path(__file__).resolve().parents[4] / "packages" / "mock-data" / "rakes"


def epc(vehicle_no: str) -> str:
    return ("E28011" + hashlib.sha1(vehicle_no.encode()).hexdigest()[:18]).upper()


def lhb_rake(rng: random.Random) -> dict:
    layout = ["LWLRRM"] + ["LWFAC"] + ["LWACCW"] * 4 + ["LWCBAC"] + ["LWACCN"] * 14 + ["LWLRRM"]
    used: set[str] = set()
    stock = [
        {
            "position": 1,
            "vehicle_no": "30251",
            "stock_type": "LOCO",
            "type_code": "WAP-7",
            "bogie_type": "Co-Co",
            "owning_railway": "ER",
            "base_depot": "HWH ELS (simulated)",
        }
    ]
    for i, code in enumerate(layout, start=2):
        while (no := f"{rng.choice([19, 20, 21, 22, 23])}{rng.randint(1000, 9999)}") in used:
            pass
        used.add(no)
        stock.append(
            {
                "position": i,
                "vehicle_no": no,
                "stock_type": "LHB",
                "type_code": code,
                "bogie_type": "FIAT",
                "owning_railway": "ER",
                "base_depot": "HWH Coaching Depot (simulated)",
            }
        )
    return {
        "rake_id": "LHB-RAJ-01",
        "description": "Synthetic 22-coach LHB Rajdhani-style rake + WAP-7 (fictional numbers)",
        "default_train_no": "12301",
        "stock": stock,
    }


def boxnhl_rake(rng: random.Random) -> dict:
    stock = [
        {
            "position": 1,
            "vehicle_no": "41062",
            "stock_type": "LOCO",
            "type_code": "WAG-9",
            "bogie_type": "Co-Co",
            "owning_railway": "NR",
            "base_depot": "GZB ELS (simulated)",
        }
    ]
    used: set[str] = set()
    for i in range(2, 60):
        while True:
            no = make_wagon_number(
                10, rng.choice([1, 3, 6, 8, 16]), rng.randint(15, 24), rng.randint(1000, 9999)
            )
            if no not in used:
                break
        used.add(no)
        assert parse_vehicle_number(no).valid
        stock.append(
            {
                "position": i,
                "vehicle_no": no,
                "stock_type": "WAGON",
                "type_code": "BOXNHL",
                "bogie_type": "CASNUB 22HS",
                "owning_railway": no[2:4],
                "base_depot": "TKD ROH depot (simulated)",
            }
        )
    return {
        "rake_id": "BOXNHL-01",
        "description": "Synthetic 58-wagon BOXNHL coal rake + WAG-9 (fictional numbers)",
        "default_train_no": None,
        "stock": stock,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261206)
    for rake in (lhb_rake(rng), boxnhl_rake(rng)):
        for v in rake["stock"]:
            v["rfid_epc"] = epc(v["vehicle_no"])
        path = OUT / f"{rake['rake_id'].lower()}.json"
        path.write_text(json.dumps(rake, indent=2) + "\n")
        print(f"wrote {path.name}: {len(rake['stock'])} vehicles")


if __name__ == "__main__":
    main()
