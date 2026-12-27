"""Matched solver work on the same nine public states, with the same seeds."""

import csv
import gc
import json
import statistics
import sys
import time
from pathlib import Path

import bpdraw
import compact

ROOT = Path(__file__).resolve().parent


def recorded_states():
    history = {}
    for number, rows in enumerate(json.loads((ROOT / "wudc2026.json").read_text()), 1):
        state = {k: history.setdefault(k, bpdraw.Team()) for room in rows for k, _ in room}
        yield number, state
        for room in rows:
            high = max(state[k].points for k, _ in room)
            for p, (k, rank) in enumerate(room):
                t = state[k]
                t.pulls += int(t.points < high)
                t.points += 4 - rank
                t.uses[p] += 1


def measure(state):
    times = {"hungarian": [], "compact": []}
    stats = {}
    objectives = set()
    for seed in (7, 11, 19):
        order = ["hungarian", "compact"] if seed != 11 else ["compact", "hungarian"]
        for solver in order:
            gc.collect()
            start = time.perf_counter()
            if solver == "hungarian":
                rooms, cost = bpdraw.pair(state, seed)
            else:
                rooms, cost = compact.pair(state, seed, stats)
            times[solver].append((time.perf_counter() - start) * 1000)
            if bpdraw.check(state, rooms) != (cost, True):
                raise AssertionError(solver)
            objectives.add(cost)
    if len(objectives) != 1:
        raise AssertionError("objectives disagree")
    return dict(
        teams=len(state),
        cost=objectives.pop(),
        matrix_entries=len(state) ** 2,
        routes=stats["routes"],
        profiles=stats["profiles"],
        **{k + "_ms": round(statistics.median(v), 3) for k, v in times.items()},
    )


if __name__ == "__main__":
    print(sys.version)
    reports = []
    for n, state in recorded_states():
        row = {"round": n, **measure(state)}
        reports.append(row)
        print(row, flush=True)
    with (ROOT / "scale.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=reports[0], lineterminator="\n")
        w.writeheader()
        w.writerows(reports)
