"""Step 2: share a limited worker pool between the aircraft, one day at a time.

The bay and the order of aircraft in each bay come from step 1. An aircraft can
start once it has arrived and its bay is empty, even if that is before its
planned start day.
"""
from make_data import load_fleet
from schedule import load_plan

# Invented values for the demo.
WORKER_POOL = 96
MIN_FRACTION = 0.6  # smallest crew, as a share of the normal crew
MAX_FRACTION = 1.6  # largest crew, as a share of the normal crew


def allocate(fleet, plan, pool=WORKER_POOL):
    """Return (jobs by ID, list of {ID: workers} for each day)."""
    jobs, queues = {}, {}
    for a in sorted(fleet, key=lambda a: (plan[a["id"]]["start"], a["id"])):
        job = {
            "id": a["id"],
            "bay": plan[a["id"]]["bay"],
            "arrival": a["arrival"],
            "work": a["crew"] * a["duration"],  # worker-days
            "min": round(a["crew"] * MIN_FRACTION),
            "max": round(a["crew"] * MAX_FRACTION),
            "done": 0,
            "start": None,
            "finish": None,
        }
        if job["min"] > pool:
            raise ValueError(f"{a['id']} needs at least {job['min']} workers but the pool is {pool}.")
        jobs[a["id"]] = job
        queues.setdefault(job["bay"], []).append(job)

    daily = []
    while any(j["finish"] is None for j in jobs.values()):
        day = len(daily)
        # Only the first unfinished aircraft in each bay's queue can be worked on.
        active = []
        for queue in queues.values():
            job = next((j for j in queue if j["finish"] is None), None)
            if job and job["arrival"] <= day:
                active.append(job)
        # Least work left goes first. Everyone who fits gets a minimum crew...
        active.sort(key=lambda j: j["work"] - j["done"])
        free, running, give = pool, [], {}
        for job in active:
            if free >= job["min"]:
                give[job["id"]] = job["min"]
                free -= job["min"]
                running.append(job)
        # ...then spare workers are dealt out one at a time.
        improved = True
        while free > 0 and improved:
            improved = False
            for job in running:
                if free > 0 and give[job["id"]] < job["max"]:
                    give[job["id"]] += 1
                    free -= 1
                    improved = True
        for job in running:
            if job["start"] is None:
                job["start"] = day
            job["done"] += give[job["id"]]
            if job["done"] >= job["work"]:
                job["finish"] = day + 1
        daily.append(give)
    return jobs, daily


def main():
    fleet, plan = load_fleet(), load_plan()["plan"]
    jobs, daily = allocate(fleet, plan)
    early = sum(j["start"] < plan[i]["start"] for i, j in jobs.items())
    used = [sum(day.values()) for day in daily]
    print(f"Worker pool: {WORKER_POOL} (made up)")
    print(f"Finish day with shared workers: {len(daily)}")
    print(f"Peak workers in use: {max(used)}")
    print(f"Average workers in use: {sum(used) / len(used):.1f}")
    print(f"Aircraft starting earlier than planned: {early} of {len(jobs)}")


if __name__ == "__main__":
    main()
