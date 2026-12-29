from itertools import combinations

import pulp
import pytest
from PIL import Image

import animate
from make_data import load_fleet, make_fleet
from schedule import BAYS, WIDE_BAY, load_plan, describe, solve
from workers import WORKER_POOL, allocate

FLEET = load_fleet()
PLAN = load_plan()["plan"]
JOBS, DAILY = allocate(FLEET, PLAN)
BOTH = pytest.mark.parametrize("stays", [PLAN, JOBS], ids=["planned", "shared-workers"])


def test_data_matches_the_seed():
    assert FLEET == make_fleet()
    assert [a["id"] for a in FLEET] == [f"DEMO-{n:02d}" for n in range(1, 25)]


@BOTH
def test_no_two_aircraft_overlap_in_a_bay(stays):
    for one, two in combinations(stays.values(), 2):
        if one["bay"] == two["bay"]:
            assert one["finish"] <= two["start"] or two["finish"] <= one["start"]


@BOTH
def test_every_aircraft_finishes(stays):
    assert set(stays) == {a["id"] for a in FLEET}
    assert all(s["finish"] is not None and s["finish"] > s["start"] for s in stays.values())


@BOTH
def test_none_starts_before_it_arrives(stays):
    assert all(stays[a["id"]]["start"] >= a["arrival"] for a in FLEET)


@BOTH
def test_wide_aircraft_use_the_wide_bay(stays):
    assert all(s["bay"] in BAYS for s in stays.values())
    assert all(stays[a["id"]]["bay"] == WIDE_BAY for a in FLEET if a["body"] == "wide")


def test_daily_workers_never_exceed_the_pool():
    assert all(sum(day.values()) <= WORKER_POOL for day in DAILY)


def test_all_work_is_done():
    for a in FLEET:
        assert sum(day.get(a["id"], 0) for day in DAILY) >= a["crew"] * a["duration"]


def test_next_aircraft_starts_early_when_the_bay_is_free():
    fleet = [{"id": "A", "arrival": 0, "crew": 10, "duration": 8},
             {"id": "B", "arrival": 0, "crew": 10, "duration": 8}]
    plan = {"A": {"bay": "Bay 1", "start": 0}, "B": {"bay": "Bay 1", "start": 8}}
    jobs, _ = allocate(fleet, plan, pool=100)
    assert jobs["A"]["finish"] == 5
    assert jobs["B"]["start"] == 5


def test_small_model_is_solved_to_proven_optimum():
    fleet = [{"id": "A", "body": "wide", "arrival": 0, "duration": 4},
             {"id": "B", "body": "wide", "arrival": 0, "duration": 3}]
    result = solve(fleet, time_limit=30)
    assert result["proven_optimal"]
    assert result["finish_day"] == 7


def test_time_limit_is_never_called_optimal():
    proven, outcome = describe(pulp.LpSolveStatus.TimeLimit)
    assert not proven
    assert "time limit" in outcome


def test_drawing_refuses_a_double_booked_bay():
    stays = {"A": {"bay": "Bay 1", "start": 0, "finish": 3},
             "B": {"bay": "Bay 1", "start": 2, "finish": 5}}
    with pytest.raises(ValueError, match="holds both"):
        animate.occupancy(stays, 2)


@pytest.mark.parametrize("path,stays,log", [
    (animate.PLAN_GIF, PLAN, None), (animate.WORKER_GIF, JOBS, DAILY)],
    ids=["planned", "shared-workers"])
def test_gif_draws_every_aircraft_and_is_small(tmp_path, path, stays, log):
    info = animate.render(tmp_path / path.name, "test", FLEET, stays, log)
    assert info["aircraft_drawn"] == len(FLEET)
    assert info["bytes"] < animate.MAX_BYTES
    with Image.open(path) as committed:
        assert committed.n_frames > 1
    assert path.stat().st_size < animate.MAX_BYTES
