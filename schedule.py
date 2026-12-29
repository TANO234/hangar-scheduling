"""Step 1: choose each aircraft's bay and start day with a PuLP model (CBC solver).

The plan assumes normal crew sizes and ignores the shared worker pool.
"""
import json
from itertools import combinations
from pathlib import Path

import pulp

from make_data import load_fleet

BAYS = ["Bay 1", "Bay 2", "Bay 3", "Bay 4", "Bay 5", "Bay W"]
WIDE_BAY = "Bay W"  # the only bay that fits a wide aircraft; narrow ones may use it too
TIME_LIMIT = 60  # seconds

PLAN_FILE = Path(__file__).parent / "results" / "schedule.json"


def lower_bound(fleet):
    """A finish day that no plan at normal crew sizes can beat."""
    own = max(a["arrival"] + a["duration"] for a in fleet)
    wide = [a for a in fleet if a["body"] == "wide"]
    one_bay = max(
        (w["arrival"] + sum(a["duration"] for a in wide if a["arrival"] >= w["arrival"]) for w in wide),
        default=0)
    return max(own, one_bay)


def describe(status):
    """Turn the solver's stop reason into (proven optimal, plain English)."""
    if status == pulp.LpSolveStatus.Optimal:
        return True, "proven optimal"
    if status == pulp.LpSolveStatus.TimeLimit:
        return False, "stopped on the time limit; best plan found, not proven optimal"
    return False, f"not proven optimal (solver stop reason: {pulp.LpSolveStatus(status).name})"


def solve(fleet, bays=BAYS, wide_bay=WIDE_BAY, time_limit=TIME_LIMIT):
    horizon = max(a["arrival"] for a in fleet) + sum(a["duration"] for a in fleet)
    big_m = horizon + 10
    model = pulp.LpProblem("hangar", pulp.LpMinimize)
    finish_all = model.add_variable("finish_all", lowBound=0)
    start = {a["id"]: model.add_variable(f"start_{i}", lowBound=a["arrival"], cat="Integer")
             for i, a in enumerate(fleet)}
    use = {(a["id"], b): model.add_variable(f"use_{i}_{k}", cat="Binary")
           for i, a in enumerate(fleet) for k, b in enumerate(bays)}

    # Finish everything as early as possible; then prefer earlier starts.
    model += 100000 * finish_all + pulp.lpSum(start.values())

    for a in fleet:
        model += finish_all >= start[a["id"]] + a["duration"]
        model += pulp.lpSum(use[a["id"], b] for b in bays) == 1
        if a["body"] == "wide":
            model += use[a["id"], wide_bay] == 1

    for (i, a), (j, c) in combinations(enumerate(fleet), 2):
        for k, b in enumerate(bays):
            first = model.add_variable(f"first_{i}_{j}_{k}", cat="Binary")
            apart = big_m * (2 - use[a["id"], b] - use[c["id"], b])
            model += start[c["id"]] >= start[a["id"]] + a["duration"] - big_m * (1 - first) - apart
            model += start[a["id"]] >= start[c["id"]] + c["duration"] - big_m * first - apart

    stats = model.solve(pulp.COIN_CMD(msg=False, timeLimit=time_limit))
    if not stats.has_solution:
        raise RuntimeError(f"No usable plan found within {time_limit} seconds.")

    proven, outcome = describe(stats.status)
    plan = {}
    for a in fleet:
        bay = next(b for b in bays if pulp.value(use[a["id"], b]) > 0.5)
        day = int(round(pulp.value(start[a["id"]])))
        plan[a["id"]] = {"bay": bay, "start": day, "finish": day + a["duration"]}
    return {
        "plan": plan,
        "proven_optimal": proven,
        "outcome": outcome,
        "seconds": round(stats.time, 1),
        "time_limit": time_limit,
        "finish_day": max(p["finish"] for p in plan.values()),
        "lower_bound": lower_bound(fleet),
    }


def load_plan():
    return json.loads(PLAN_FILE.read_text())


def peak_workers(fleet, plan):
    """Most workers the plan would need on one day at normal crew sizes."""
    last = max(p["finish"] for p in plan.values())
    return max(sum(a["crew"] for a in fleet if plan[a["id"]]["start"] <= day < plan[a["id"]]["finish"])
               for day in range(last))


def main():
    fleet = load_fleet()
    print(f"Solving for {len(fleet)} made-up aircraft (time limit {TIME_LIMIT} s)...")
    result = solve(fleet)
    PLAN_FILE.parent.mkdir(exist_ok=True)
    PLAN_FILE.write_text(json.dumps(result, indent=2) + "\n")
    print(f"Solver: {result['outcome']} ({result['seconds']} s)")
    print(f"Planned finish day: {result['finish_day']}")
    print(f"Simple lower bound: day {result['lower_bound']}")
    print(f"Peak workers the plan would need: {peak_workers(fleet, result['plan'])}")


if __name__ == "__main__":
    main()
