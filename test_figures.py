"""Exact support, source sensitivity and Monte Carlo errors in the two illustrations."""

from copy import deepcopy
import unittest
import xml.etree.ElementTree as ET

import figures as f
from audit import wilson


class Figures(unittest.TestCase):
    def test_marginals_from_orders(self):
        rows = f.rows(f.OUT / "orders.csv")
        weights, seats, total, swaps, cycles = f.derangements(rows)
        self.assertEqual((len(swaps), len(cycles), total), (3, 6, 576))
        self.assertEqual(set(seats.values()), {192})
        self.assertEqual(sum(weights["bpdraw"][k] for k in swaps), total // 6)
        with self.assertRaises(ValueError):
            f.allocation(rows[:-1])

    def test_wilson_and_exact_references(self):
        rows = f.rows(f.OUT / "events.csv")
        for row in rows:
            if row["event"] == "variable":
                lo, hi = wilson(int(row["hits"]), int(row["n"]))
                self.assertAlmostEqual(lo, float(row["lo"]))
                self.assertAlmostEqual(hi, float(row["hi"]))
        bad = deepcopy(rows)
        next(
            r
            for r in bad
            if r["case"] == "801"
            and r["event"] == "variable"
            and r["method"] == "compact"
        )["exact_hits"] = "7"
        with self.assertRaises(ValueError):
            f.promotion(bad)

    def test_vector_replay(self):
        for source, method, name in [
            ("orders", f.allocation, "four"),
            ("events", f.promotion, "promotion"),
        ]:
            svg = method(f.rows(f.OUT / (source + ".csv")))
            self.assertEqual(svg, (f.OUT / (name + ".svg")).read_text(encoding="utf8"))
            tree = ET.fromstring(svg)
            self.assertTrue(tree.find("{*}title").text and tree.find("{*}desc").text)
            self.assertFalse(tree.findall(".//{*}image"))
            self.assertFalse(tree.findall(".//{*}script"))

    def test_cycle_directions_and_contested_room(self):
        import json
        from collections import Counter

        for row in f.rows(f.OUT / "orders.csv"):
            cycles = f.cycles(row["room"])
            links = {a: b for c in cycles for a, b in zip(c, c[1:] + c[:1])}
            self.assertEqual(links, dict(zip(row["room"], "ABCD")))
        tree = f.lottery(json.loads((f.OUT / "tie72.json").read_text()))
        self.assertEqual(
            {k: sorted(map(len, v.values())) for k, v in tree.items()},
            {"T00": [2, 2], "T02": [6]},
        )
        self.assertEqual(
            Counter(
                key
                for key, groups in tree.items()
                for tails in groups.values()
                for _ in tails
            ),
            {"T00": 4, "T02": 6},
        )
