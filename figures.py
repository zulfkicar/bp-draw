"""Figures from the complete enumeration and the per-history Monte Carlo records."""

from collections import Counter
from csv import DictReader
from fractions import Fraction
from math import isclose
from pathlib import Path
import json
from vector import Plate, INK, OCHRE, VIOLET, FAINT

OUT = Path(__file__).resolve().parent / "results"


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(DictReader(stream))


def derangements(records):
    """Four names, four ordered positions. Weight is the number of shuffle pairs."""
    order = "ABCD"
    weights = {k: {} for k in ("bpdraw", "compact", "uniform")}
    for row in records:
        m, r = row["method"], row["room"]
        if sorted(r) != list(order) or any(x == y for x, y in zip(order, r)):
            raise ValueError("Expected a four-team derangement")
        if m not in ("bpdraw", "compact") or r in weights[m]:
            raise ValueError("Duplicate arrangement or unknown method")
        weights[m][r] = int(row["weight"])
        u = int(row["uniform"])
        if weights["uniform"].setdefault(r, u) != u:
            raise ValueError("Conflicting uniform references")
    ref = weights["uniform"]
    n = sum(ref.values())
    if n != 24**2 or len(ref) != 9 or len(set(ref.values())) != 1:
        raise ValueError("Incomplete uniform support")
    joint = []
    for mass in weights.values():
        if (
            mass.keys() != ref.keys()
            or sum(mass.values()) != n
            or min(mass.values()) < 0
        ):
            raise ValueError("Incomplete shuffle enumeration")
        slots = Counter()
        for room, count in mass.items():
            for p, name in enumerate(room):
                slots[name, p] += count
        joint.append(slots)
    if not joint[0] == joint[1] == joint[2]:
        raise ValueError(
            "Position marginals differ; separate the panels before plotting"
        )
    # A fixed-point-free permutation is two swaps iff its square is the identity.
    swaps = sorted(
        r for r in ref if all(r[order.index(x)] == y for x, y in zip(r, order))
    )
    return weights, joint[0], n, swaps, sorted(set(ref) - set(swaps))


def cycles(room):
    """A → B means that team A occupies the former seat of B."""
    if sorted(room) != list("ABCD"):
        raise ValueError("Expected a permutation of ABCD")
    successor = dict(zip(room, "ABCD"))
    result = []
    while successor:
        x = min(successor)
        cycle = []
        while x in successor:
            cycle.append(x)
            x = successor.pop(x)
        result.append("".join(cycle))
    return result


def glyph(f, x, room):
    ring = cycles(room)
    # Lay each cycle out in traversal order, so crossings never obscure direction.
    corners = [(x - 26, 92), (x + 26, 92), (x + 26, 144), (x - 26, 144)]
    if len(ring) == 1:
        for a, b in zip(corners, corners[1:] + corners[:1]):
            f.arrow(a, b, VIOLET)
    else:
        f.arrow(corners[0], corners[1], OCHRE, True)
        f.arrow(corners[3], corners[2], OCHRE, True)
        corners[2], corners[3] = corners[3], corners[2]
    for (cx, cy), name in zip(corners, "".join(ring), strict=True):
        f.type(cx, cy + 6, name, 19, italic=True)


def allocation(records):
    weights, seats, n, swaps, rings = derangements(records)
    if not (len(swaps) == 3 and len(rings) == 6):
        raise ValueError("Expected exactly three pairs of swaps and six four-cycles.")
    odds = {Fraction(v, n) for v in seats.values()}
    if len(odds) != 1:
        raise ValueError("Not all eligible positions have equal probability")
    f = Plate(
        433,
        "Nine ways to change every team’s speaking position",
        "Each column shows one way to seat the four teams. "
        "Each team gets its three possible seats equally often, but some full draws occur more often than others.",
    )
    xs = [205 + i * 95 + (22 if i >= 3 else 0) for i in range(9)]
    f.type(19, 35, "Swap pattern", 17, "start", italic=True)
    for first, last, head, color in [
        (0, 2, "Two pairs swap seats", OCHRE),
        (3, 8, "Four teams rotate seats", VIOLET),
    ]:
        f.type((xs[first] + xs[last]) / 2, 35, head, 21, bold=True, ink=color)
        f.line(xs[first] - 43, 51, xs[last] + 43, 51, color, 1.6)
    f.type(19, 106, "How teams", 17, "start", italic=True)
    f.type(19, 130, "move", 17, "start", italic=True)
    f.type(19, 192, "Seat order", 17, "start", italic=True)
    for x, r in zip(xs, swaps + rings, strict=True):
        glyph(f, x, r)
        f.type(x, 192, r, 16, code=True)
    f.line(17, 208, 1065, 208, weight=1.5)
    f.line((xs[2] + xs[3]) / 2, 219, (xs[2] + xs[3]) / 2, 327, FAINT)
    for i, (solver, caption) in enumerate(
        [("uniform", "Uniform"), ("bpdraw", "Hungarian"), ("compact", "Compact")]
    ):
        y = 237 + 40 * i
        f.type(19, y, caption, 18, "start", bold=i > 0)
        for x, r in zip(xs, swaps + rings, strict=True):
            f.type(x, y, weights[solver][r], 17, code=True)
    f.line(17, 338, 1065, 338, weight=1.5)
    f.type(
        19,
        367,
        f"A → B means A takes B’s old seat. The teams started in order A B C D. Each row adds up to {n}.",
        16,
        "start",
    )
    f.type(
        19,
        398,
        f"Each team has a {odds.pop()} chance of getting each new seat. Some full draws still occur more often than others.",
        17,
        "start",
        italic=True,
    )
    return f.svg()


def lottery(example):
    """Group the enumeration by the team receiving the contested place, then by upper room."""
    state = example["state"]
    plans = example["exact"]["whole"]
    allocation = {}
    for encoded, mass in plans.items():
        top, bottom = [tuple(room.split(",")) for room in encoded.split("/")]
        if mass != 1 or sorted(top + bottom) != sorted(state):
            raise ValueError(
                "This worked example requires equally weighted distinct outcomes"
            )
        a, b = (
            [x for x in ("T00", "T02") if x in top],
            [x for x in ("T00", "T02") if x in bottom],
        )
        if (
            len(a) != 1
            or len(b) != 1
            or any(state[a[0]][k] != state[b[0]][k] for k in ("points", "pulls"))
        ):
            raise ValueError("Two tied teams must compete for one place")
        allocation.setdefault(a[0], {}).setdefault(top, []).append(bottom)
    if (
        len(allocation) != 2
        or sum(map(len, allocation.values())) != 3
        or len(plans) != 10
    ):
        raise ValueError("Unexpected support for tie72")
    return allocation


def room_code(room):
    return "".join(str(int(t[1:])) for t in room)


def promotion(records, example=None):
    """Preselected variable-promotion teams plus the separate discovery illustration."""
    selected = ["801", "1602", "1603", "tie72"]
    methods = [
        ("hungarian", "Hungarian"),
        ("compact", "Compact"),
        ("uniform1", "Uniform run 1"),
        ("uniform2", "Uniform run 2"),
    ]
    data = {}
    for row in records:
        case, method = row["case"], row["method"]
        if (
            row["event"] != "variable"
            or case not in selected
            or method not in {m for m, _ in methods}
        ):
            continue
        if (case, method) in data:
            raise ValueError("Duplicate event estimate")
        rate = int(row["hits"]) / int(row["n"])
        if not (
            isclose(rate, float(row["rate"]))
            and float(row["lo"]) <= rate <= float(row["hi"])
        ):
            raise ValueError("Inconsistent simulation estimates")
        data[case, method] = row
    if len(data) != len(selected) * len(methods):
        raise ValueError("Incomplete planned comparisons")
    sizes = {int(r["n"]) for r in data.values()}
    if len(sizes) != 1:
        raise ValueError("A common sample size is required for this caption")
    if example is None:
        example = json.loads((OUT / "tie72.json").read_text(encoding="utf8"))
    tree = lottery(example)
    total = sum(len(v) for groups in tree.values() for v in groups.values())
    f = Plate(
        583,
        "Two tied teams competing for one place",
        "Team 0 moves up in four of the ten best draws. Team 2 moves up in six. "
        "The right panel compares simulated results with the exact chances of moving up.",
    )
    f.type(19, 28, "I.  Two teams, one place", 21, "start", bold=True)
    f.type(491, 28, "II.  Chance of moving up", 21, "start", bold=True)
    f.line(18, 42, 453, 42)
    f.line(490, 42, 1073, 42)
    f.line(470, 11, 470, 548, FAINT, 0.9)
    for x, s in [(123, "Moves up"), (257, "Upper room"), (395, "Lower room")]:
        f.type(x, 70, s, 16, italic=True)
    y = 100
    branches = []
    for team, group in sorted(tree.items()):
        col = VIOLET if team == "T00" else OCHRE
        start = y
        upper = []
        for top, tails in sorted(group.items()):
            y0 = y
            for bottom in sorted(tails):
                f.type(395, y + 5, room_code(bottom), 16, code=True)
                y += 37
            mid = (y0 + y - 37) / 2
            upper.append(mid)
            f.type(257, mid + 5, room_code(top), 16, code=True)
            for leaf in range(y0, y, 37):
                f.line(286, mid, 360, leaf, col, 1.4)
        mid = (start + y - 37) / 2
        for high in upper:
            f.line(162, mid, 224, high, col, 1.6)
        count = sum(map(len, group.values()))
        branches.append(mid)
        f.type(123, mid - 3, "Team " + str(int(team[1:])), 17, bold=True, ink=col)
        f.type(123, mid + 20, f"{count}/{total}", 17)
        if team == "T00":
            row = data["tie72", "hungarian"]
            if row["team"] != team or Fraction(
                int(row["exact_hits"]), int(row["labelled"])
            ) != Fraction(count, total):
                raise ValueError("Event reference and independent tree disagree")
    center = sum(branches) / 2
    for yy, col in zip(branches, (VIOLET, OCHRE)):
        f.line(44, center, 84, yy, col, 1.7)
    f.type(13, center + 5, "Tie", 16, "start", italic=True)
    f.line(18, 465, 453, 465, FAINT)
    f.type(20, 494, "Each path is one of the ten best draws.", 17, "start", bold=True)
    f.type(20, 519, "Each digit is a team, in OG, OO, CG, CO order.", 16, "start")
    f.type(20, 544, "Both teams had six points and had moved up twice.", 16, "start")
    f.type(
        20,
        568,
        "Team 0 moves up in four draws. Team 2 moves up in six.",
        14,
        "start",
        italic=True,
    )

    def pos(value):
        return 635 + 570 * (value - 0.15)

    f.type(918, 68, "Rate", 15, "end", italic=True)
    f.type(1010, 68, "95% interval", 15, italic=True)
    for v in range(15, 56, 10):
        loc = pos(v / 100)
        f.type(loc, 67, str(v) + "%", 14)
        f.line(loc, 73, loc, 78, INK)
    f.line(pos(0.15), 78, pos(0.55), 78)
    for i, case in enumerate(selected):
        members = [data[case, k] for k, _ in methods]
        teams = {m["team"] for m in members}
        truth = {Fraction(int(m["exact_hits"]), int(m["labelled"])) for m in members}
        if len(teams) != 1 or len(truth) != 1:
            raise ValueError("Target mismatch")
        ref = truth.pop()
        y = 102 + i * 111
        where = "Example at left" if i == 3 else "Case " + case
        f.type(491, y, f"{where} · team {int(teams.pop()[1:])}", 16, "start", bold=True)
        f.type(
            1066,
            y,
            f"Exact: {ref}  ({float(ref):.1%})",
            16,
            "end",
            italic=True,
            ink=VIOLET,
        )
        f.line(pos(ref), y + 10, pos(ref), y + 90, VIOLET, 1.8)
        for j, ((_, name), r) in enumerate(zip(methods, members)):
            est, lo, hi = [float(r[key]) for key in ("rate", "lo", "hi")]
            if not 0.15 <= lo <= hi <= 0.55:
                raise ValueError("Review axes")
            yy = y + 22 + 19 * j
            f.type(501, yy + 5, name, 15, "start")
            f.line(pos(lo), yy, pos(hi), yy, INK, 3)
            f.line(pos(est), yy - 5, pos(est), yy + 5, INK, 2)
            f.type(919, yy + 5, f"{est * 100:.2f}", 14, "end", code=True)
            f.type(1010, yy + 5, f"{lo * 100:.2f}–{hi * 100:.2f}", 14, code=True)
        if i != 3:
            f.line(491, y + 94, 1073, y + 94, FAINT, 0.8)
    f.type(
        492,
        548,
        f"Each row gives the percentage for {sizes.pop():,} draws.",
        15,
        "start",
    )
    f.type(
        492,
        569,
        "Purple: exact chance. Black: estimate and 95% interval.",
        15,
        "start",
    )
    return f.svg()


def render(folder=OUT):
    example = json.loads((folder / "tie72.json").read_text(encoding="utf8"))
    (folder / "four.svg").write_text(
        allocation(rows(folder / "orders.csv")), encoding="utf8", newline="\n"
    )
    (folder / "promotion.svg").write_text(
        promotion(rows(folder / "events.csv"), example), encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    render()
