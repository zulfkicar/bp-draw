"""Replay public WUDC 2026 prelims; retain only anonymous seat/rank tuples."""

import argparse
import csv
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

from bpdraw import POS, Team, check
from bpdraw import pair as hungarian
from compact import pair

ROOT = Path(__file__).resolve().parent
URL = "https://wudc2026.calicotab.com/open/results/round/{}/?view=debate"


def parse(html):
    match = re.search(
        r'<script id="vue-tables-data" type="application/json">([^<]+)</script>', html
    )
    if not match:
        raise ValueError("No published table found")
    tables = json.loads(match.group(1))
    if len(tables) != 1:
        raise ValueError("Unexpected number of tables")
    t = tables[0]
    seats = [x["key"] for x in t["head"]]
    seen = set()
    rooms = []
    for row in t["data"]:
        room = []
        for role in POS:
            detail = row[seats.index(role)]["popover"]
            links = [
                v["link"]
                for v in detail["content"]
                if "/participants/team/" in v.get("link", "")
            ]
            place = re.search(r" placed ([1-4])(?:st|nd|rd|th)$", detail["title"])
            if not place or len(links) != 1 or links[0] in seen:
                raise ValueError("ambiguous result or repeated team")
            seen.add(links[0])
            room.append((links[0], int(place[1])))
        if sorted(r for _, r in room) != [1, 2, 3, 4]:
            raise ValueError("nonstandard ballot")
        rooms.append(room)
    return rooms


def fetch():
    ids, draws = {}, []
    for r in range(1, 10):
        req = Request(
            URL.format(r), headers={"User-Agent": "BPDraw/1.0 (academic draw replication)"}
        )
        with urlopen(req, timeout=25) as response:
            rooms = parse(response.read(3_000_000).decode("utf8"))
        print(f"Round {r}: {len(rooms)} rooms", flush=True)
        draws.append(
            [[(ids.setdefault(k, len(ids) + 1), rank) for k, rank in room] for room in rooms]
        )
    return draws


def study(draws, reference=False):
    history = {}
    results = []
    for r, rows in enumerate(draws, 1):
        rooms = [tuple(k for k, _ in room) for room in rows]
        ranks = {k: v for room in rows for k, v in room}
        state = {k: history.setdefault(k, Team()) for k in sorted(ranks)}
        incomplete = sum(sum(t.uses) != r - 1 for t in state.values())
        if len(state) != 4 * len(rooms):
            raise ValueError("missing team")
        cost = sum(state[x].uses[p] for room in rooms for p, x in enumerate(room))
        try:
            _, priority = check(state, rooms)
            eligible = True
        except ValueError:
            eligible, priority = False, None
        counts = {}
        plan, bound = pair(state, 2026 + r, counts)
        if check(state, plan) != (bound, True):
            raise AssertionError(r)
        if reference and hungarian(state, 2026 + r)[1] != bound:
            raise AssertionError("solvers disagree")
        results.append(
            dict(
                round=r,
                teams=len(state),
                short_history=incomplete,
                pool_legal=eligible,
                priority=priority,
                recorded=cost,
                optimal=bound,
                **counts,
            )
        )
        # Replay recorded outcomes, never counterfactual placements. A prior
        # promotion is inferred solely from the highest team points in that room.
        for room in rooms:
            level = max(state[k].points for k in room)
            for p, k in enumerate(room):
                t = state[k]
                t.pulls += int(t.points < level)
                t.points += 4 - ranks[k]
                t.uses[p] += 1
    return results


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--fetch", type=Path, metavar="NEW_FILE",
                     help="download a separate copy of the public results, then exit")
    arg.add_argument("--reference", action="store_true")
    opts = arg.parse_args()
    if opts.fetch is not None:
        if opts.reference or opts.fetch.exists():
            arg.error("--fetch requires a new filename and cannot be combined with --reference")
        drawings = fetch()
        with opts.fetch.open("x", encoding="utf8", newline="\n") as out:
            out.write(json.dumps(drawings, separators=(",", ":")) + "\n")
        raise SystemExit(0)

    from cases import archive_data

    scores = study(archive_data(), opts.reference)
    with (ROOT / "wudc2026.csv").open(encoding="utf8", newline="") as f:
        saved = list(csv.DictReader(f))
    if len(scores) != len(saved):
        raise SystemExit("Round count differs from the published table")
    for row, expected in zip(scores, saved, strict=True):
        actual = {k: ("" if v is None else str(v)) for k, v in row.items()}
        if actual != expected:
            raise SystemExit(f"Mismatch in round {row['round']}: {actual} != {expected}")
        print(*row.values())
