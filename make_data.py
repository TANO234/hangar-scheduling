"""Create the made-up demo fleet.

Every number in this file is invented for the demo. None of it is industry data.
"""
import json
import random
from pathlib import Path

SEED = 7
N_AIRCRAFT = 24
N_WIDE = 6
LAST_ARRIVAL_DAY = 140

# Invented job durations in days at normal crew size.
DURATIONS = {
    "LINE": {"narrow": 9, "wide": 15},
    "CABIN": {"narrow": 17, "wide": 24},
    "STRUCTURE": {"narrow": 29, "wide": 37},
    "OVERHAUL": {"narrow": 46, "wide": 58},
}
# Invented normal crew sizes.
CREW = {"narrow": 18, "wide": 34}

DATA_FILE = Path(__file__).parent / "data" / "aircraft.json"


def make_fleet(seed=SEED):
    rng = random.Random(seed)
    bodies = ["wide"] * N_WIDE + ["narrow"] * (N_AIRCRAFT - N_WIDE)
    rng.shuffle(bodies)
    arrivals = sorted(rng.randint(0, LAST_ARRIVAL_DAY) for _ in range(N_AIRCRAFT))
    fleet = []
    for number, (body, arrival) in enumerate(zip(bodies, arrivals), start=1):
        job = rng.choice(list(DURATIONS))
        fleet.append({
            "id": f"DEMO-{number:02d}",
            "body": body,
            "job": job,
            "arrival": arrival,
            "duration": DURATIONS[job][body],
            "crew": CREW[body],
        })
    return fleet


def load_fleet():
    return json.loads(DATA_FILE.read_text())["aircraft"]


def main():
    fleet = make_fleet()
    DATA_FILE.parent.mkdir(exist_ok=True)
    DATA_FILE.write_text(json.dumps(
        {"note": "MADE-UP DATA for demonstration only.", "seed": SEED, "aircraft": fleet},
        indent=2) + "\n")
    wide = sum(a["body"] == "wide" for a in fleet)
    print(f"Wrote {len(fleet)} made-up aircraft ({wide} wide, {len(fleet) - wide} narrow), seed {SEED}.")


if __name__ == "__main__":
    main()
