# Hangar scheduling

Based on a University of Southampton team project with CORMSIS, presented to a Boeing engineer, where our team finished Runner-Up. I led the modelling. This version is a rebuild with made-up data and contains no Boeing data. It is not endorsed by Boeing.

Team: [ADD NAMES]

## The problem

A maintenance hangar has a few bays and a limited pool of workers. Each aircraft arrives on a certain day, needs a job of a certain size, and takes up one bay until the job is done. Only one bay here fits a wide aircraft. The aim is to finish all the work as early as possible.

The demo has 24 aircraft (DEMO-01 to DEMO-24: 6 wide, 18 narrow), five narrow bays, one wide-capable bay and a pool of 96 workers. **All of it is made up**, including arrival days, job durations and crew sizes.

## Step 1: Plan the bays

A PuLP model, solved with CBC, picks each aircraft's bay and start day. It assumes normal crew sizes and ignores the worker pool.

![Planned bay allocation](images/bay-allocation.gif)

*The planned schedule at normal crew sizes finishes on day 261.*

## Step 2: Share the workers

The bay and queue order come from step 1. Each day, the aircraft with the least work left are served first: everyone who fits gets a minimum crew (60% of normal), then spare workers are dealt out one at a time, up to 160% of normal. An aircraft can start once it has arrived and its bay is empty, even if that is earlier than planned. This step is a simple rule, not an optimiser.

![Shared worker allocation](images/worker-allocation.gif)

*With the shared pool of 96 workers, everything finishes on day 229.*

Both animations run one day per frame on the same timeline. The step 2 animation holds its last frame once everything is finished, so the two loop together.

## Results (made-up data only)

| | Step 1: plan | Step 2: shared workers |
|---|---|---|
| Finish day | 261 | 229 |
| Peak workers in a day | 124 (no limit applied) | 96 (the pool) |

* **Solver result:** CBC stopped on its 60-second time limit. The plan is the best it found and is **not proven optimal**.
* A separate simple bound shows that no plan at normal crew sizes can finish before day 261, so the finish day itself cannot be improved in step 1. The model also prefers earlier start days, and that part is unproven.
* In step 2, 4 of the 24 aircraft start earlier than planned, and the average number of workers in use is 77.7 of 96.
* The two finish days are **not a like-for-like comparison**. The plan would need up to 124 workers, more than the pool holds, while step 2 lets a crew grow above normal size and so shorten a job.

## How to run it

Tested with Python 3.15.3 on macOS (Apple silicon). Create a virtual environment outside the project folder, then from the project folder:

```sh
python3 -m venv ../hangar-venv
source ../hangar-venv/bin/activate
pip install -r requirements.txt

python make_data.py   # writes data/aircraft.json
python schedule.py    # step 1, about a minute; writes results/schedule.json
python workers.py     # step 2
python animate.py     # writes the two GIFs
python -m pytest
```

The repository includes the plan behind the numbers above. Running `schedule.py` again replaces it, and because the solver stops on a time limit, another machine may find a different plan.

## Known limits

* The solver does not prove optimality for 24 aircraft in the time limit.
* The worker rule is greedy and looks one day at a time.
* Step 2 does not move aircraft between bays or change their queue order.
* Work is counted as worker-days, so doubling a crew halves the time. Real jobs do not scale that cleanly.
* One kind of worker: no skills, shifts, weekends, parts or towing time.
* All data is made up, so the results say nothing about any real hangar.
