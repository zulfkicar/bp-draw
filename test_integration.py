"""End-to-end checks for the tournament CSV, exact odds, and WUDC replay."""
import csv
from collections import Counter
import io
import json
from pathlib import Path
import unittest
from itertools import permutations

import benchmark
import cases
import engine
import sampler
import worlds
from bpdraw import check

ROOT = Path(__file__).resolve().parent


class IntegratedDraw(unittest.TestCase):
    def test_tie_odds_match_complete_enumeration(self):
        raw = (ROOT / "tie.csv").read_text()
        state, _ = engine.completed_history(io.StringIO(raw))
        result = sampler.odds(state)
        self.assertEqual((result["objective"], result["draws"]), (4, 10))
        # Include both room orders, then collapse equivalent rooms.
        good = set()
        histogram = Counter()
        for field in permutations(state):
            rooms = [field[:4], field[4:]]
            try:
                cost, priority = check(state, rooms)
            except ValueError:
                continue
            if priority:
                histogram[cost] += int(rooms[0] < rooms[1])
                if cost == 4:
                    good.add(tuple(sorted(rooms)))
        self.assertEqual((min(histogram), sum(histogram.values())), (4, 1152))
        self.assertEqual((histogram[4], histogram[5]), (10, 48))
        self.assertEqual(len(good), 10)
        for name, counts in result["teams"].items():
            total = 0
            positions, partners = Counter(), Counter()
            for draw in good:
                room = next(r for r in draw if name in r)
                total += int(max(state[x].points for x in room) > state[name].points)
                positions[engine.POS[room.index(name)]] += 1
                partners.update(x for x in room if x != name)
            self.assertEqual(counts["promoted"], total)
            self.assertEqual(counts["positions"], {p: positions[p] for p in engine.POS})
            self.assertEqual(counts["same_room"], {x: partners[x] for x in state if x != name})
        self.assertEqual(result["teams"]["T00"]["promoted"], 4)
        self.assertEqual(result["teams"]["T02"]["promoted"], 6)

    def test_same_pool_room_numbers_cancel(self):
        state = {x: engine.Team() for x in "ABCDEFGH"}
        result = sampler.odds(state)
        self.assertEqual(result["draws"], 20160)
        for event in result["teams"].values():
            self.assertEqual(set(event["positions"].values()), {5040})
            self.assertEqual(set(event["same_room"].values()), {8640})
            self.assertEqual(event["promoted"], 0)
        refused = sampler.odds(state, limit=2)
        self.assertEqual(refused["status"], "refused")
        self.assertNotIn("teams", refused)

    def test_matched_and_closed_loop_tournaments(self):
        pairs = []
        by_size = {}
        for size in (20, 32, 64, 128):
            by_size[size] = []
            for seed in (11, 37, 83):
                decisions, trajectory = benchmark.experiment(size, seed)
                pairs.extend(decisions)
                by_size[size].append(trajectory)
        self.assertEqual(len(pairs), 96)
        self.assertEqual((sum(x for x, _ in pairs), sum(y for _, y in pairs)), (4422, 4096))
        self.assertEqual(sum(y < x for x, y in pairs), 56)
        self.assertTrue(all(y <= x for x, y in pairs))
        # The 64-team trials trade better round-four balance for more rematches.
        for key, uneven4, rematches in (("local", 69, 576), ("joint", 40, 597)):
            self.assertEqual(sum(t[key][0] for t in by_size[64]), uneven4)
            self.assertEqual(sum(t[key][4] for t in by_size[64]), rematches)

    def test_saved_draw_study_includes_all_histories(self):
        with (ROOT / "results" / "summary.csv").open(newline="") as stream:
            runs = list(csv.DictReader(stream))
        self.assertEqual(len({r["case"] for r in runs}), 30)
        self.assertEqual(sum(int(r["n"]) for r in runs), 900160)
        self.assertEqual(len({r["case"] for r in runs if r["canonical"]}), 20)

    def test_wudc_costs_and_coverage(self):
        replay = worlds.study(cases.archive_data())
        with (ROOT/"wudc2026.csv").open(newline="", encoding="utf-8") as f:
            saved = list(csv.DictReader(f))
        self.assertEqual(len(replay), 9)
        self.assertEqual(len(saved), 9)
        for row, ref in zip(replay, saved, strict=True):
            for k in ["round","teams","short_history","recorded","optimal","priority","pool_legal"]:
                self.assertEqual("" if row[k] is None else str(row[k]), ref[k])
            case = json.loads((ROOT/"results"/f"W{row['round']}.json").read_text())
            self.assertEqual(case["teams"], row["teams"])
            self.assertEqual({r["cost"] for r in case["runs"].values()}, {row["optimal"]})


if __name__ == "__main__":
    unittest.main()
