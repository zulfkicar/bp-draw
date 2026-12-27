"""Pair a British Parliamentary debate round, check a draw or count its exact odds."""

import argparse
import csv
import json
import sys
from collections import defaultdict
from random import Random

from bpdraw import POS, Team, advance, check
from bpdraw import pair as dense_pair
from compact import pair as compact_pair

HEADER = ["Team", "Round", "Room", "Position", "Rank"]


class InvalidDraw(ValueError):
    pass


def read(stream):
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("expected " + ",".join(HEADER))
    roster = set()
    rounds = defaultdict(list)
    for row in rows:
        if not row:
            continue
        if len(row) != 5:
            raise ValueError(f"line {rows.line_num}: expected five fields")
        name, number, room, seat, rank = map(str.strip, row)
        if not name or name[0] in "=+-@" or not name.isprintable():
            raise ValueError(f"line {rows.line_num}: invalid team ID")
        if number == "0":
            if room or seat or rank or name in roster:
                raise ValueError(f"line {rows.line_num}: duplicate or malformed roster entry")
            roster.add(name)
        elif number in "123456789" and len(number) == 1:
            if (
                not room.isdecimal()
                or int(room) < 1
                or seat not in POS
                or rank not in ("", "1", "2", "3", "4")
            ):
                raise ValueError(f"line {rows.line_num}: invalid room, position or rank")
            rounds[int(number)].append((name, int(room), seat, rank))
        else:
            raise ValueError(f"line {rows.line_num}: round must be 0–9")
    if not roster or len(roster) % 4 or sorted(rounds) != list(range(1, len(rounds) + 1)):
        raise ValueError("need a roster divisible by four and consecutive rounds")
    return {name: Team() for name in sorted(roster)}, rounds


def unpack(rows):
    seats, ranks = {}, {}
    for name, room, pos, rank in rows:
        if name in ranks or (room, pos) in seats:
            raise InvalidDraw(f"duplicate team or seat at {room} {pos}: {name}")
        seats[room, pos] = name
        ranks[name] = int(rank) if rank else None
    try:
        rooms = [tuple(seats[i, p] for p in POS) for i in sorted({i for i, _ in seats})]
    except KeyError as exc:
        raise InvalidDraw(f"missing seat {exc}") from exc
    if None in ranks.values() and any(ranks.values()):
        raise InvalidDraw("partially ranked round")
    return rooms, ranks if any(ranks.values()) else None


def entries(number, rooms, ranks):
    return [
        (name, i, pos, ranks.get(name, ""))
        for i, room in enumerate(rooms, 1)
        for pos, name in zip(POS, room)
    ]


def completed_history(source):
    """The exact lottery and its odds require a completed, eligible history."""
    state, rounds = read(source)
    for number in sorted(rounds):
        rooms, ranks = unpack(rounds[number])
        if not ranks:
            raise InvalidDraw("complete the pending round first")
        try:
            if not check(state, rooms)[1]:
                raise ValueError("previous draw did not respect promotion priority")
            advance(state, rooms, ranks)
        except ValueError as exc:
            raise InvalidDraw(f"round {number}: {exc}") from exc
    if len(rounds) >= 9:
        raise InvalidDraw("nine preliminary rounds already completed")
    return state, rounds


def sample_history(source, seed, method="subset", limit=65536):
    from sampler import sample

    state, rounds = completed_history(source)
    return state, rounds, sample(state, seed, method, limit=limit)


def run(args, source, output):
    writer = csv.writer(output, lineterminator="\n")
    if args.command == "odds":
        from sampler import odds

        state, _ = completed_history(source)
        result = odds(state, limit=args.limit)
        print(json.dumps(result, ensure_ascii=False, indent=2), file=output)
        return 0 if result["status"] == "exact" else 2
    if args.command in ("fixture", "pair", "check"):
        pair = compact_pair if args.solver == "compact" else dense_pair
    if args.command == "sample":
        state, rounds, result = sample_history(source, args.seed, args.method, args.limit)
        if args.format == "json":
            print(json.dumps(result, ensure_ascii=False), file=output)
            return 0 if result["status"] == "exact" else 2
        if result["status"] != "exact":
            raise ValueError("no sample: " + result["reason"])
        number = len(rounds) + 1
        rounds[number] = entries(number, result["rooms"], {})
    elif args.command == "fixture":
        if args.teams <= 0 or args.teams % 4:
            raise ValueError("teams must be a positive multiple of four")
        state = {f"T{i:03}": Team() for i in range(1, args.teams + 1)}
        rounds = {}
        rng = Random(f"results:{args.seed}")
        for n in range(1, args.rounds + 1):
            rooms, _ = pair(state, args.seed + n)
            ranks = {x: k for room in rooms for x, k in zip(room, rng.sample(range(1, 5), 4))}
            rounds[n] = entries(n, rooms, ranks)
            advance(state, rooms, ranks)
    else:
        state, rounds = read(source)
        reports, details = [], []
        for n in sorted(rounds):
            try:
                rooms, ranks = unpack(rounds[n])
                cost, priority = check(state, rooms)
                if args.command == "check":
                    reference, bound = pair(state, args.seed + n)
                    reports.append(
                        [
                            n,
                            cost,
                            bound,
                            priority,
                            priority and cost == bound,
                            sorted(rooms) == sorted(reference),
                        ]
                    )
                    if args.details:
                        for room in rooms:
                            high = max(state[x].points for x in room)
                            for i, x in enumerate(room):
                                t = state[x]
                                details.append(
                                    [
                                        n,
                                        x,
                                        t.points,
                                        high,
                                        high > t.points,
                                        t.pulls,
                                        *t.uses,
                                        POS[i],
                                        t.uses[i],
                                        min(t.uses),
                                    ]
                                )
                if ranks:
                    advance(state, rooms, ranks)
                elif n != len(rounds) or args.command == "pair":
                    raise InvalidDraw("complete the pending round first")
            except ValueError as exc:
                raise InvalidDraw(f"round {n}: {exc}") from exc
        if args.command == "check":
            if args.details:
                writer.writerow(
                    [
                        "Round",
                        "Team",
                        "Before",
                        "Pool",
                        "Promoted",
                        "PriorPulls",
                        "PriorOG",
                        "PriorOO",
                        "PriorCG",
                        "PriorCO",
                        "Seat",
                        "Cost",
                        "OwnMinimum",
                    ]
                )
                writer.writerows(details)
            else:
                writer.writerow(
                    [
                        "Round",
                        "Cost",
                        "PolicyMinimum",
                        "FewestPulls",
                        "PolicyOptimal",
                        "SeedMatch",
                    ]
                )
                writer.writerows(reports)
            if args.strict and any(not row[4] for row in reports):
                raise InvalidDraw("draw is legal but not optimal under the selected policy")
            return
        n = len(rounds) + 1
        if n > 9:
            raise InvalidDraw("nine preliminary rounds already completed")
        rooms, _ = pair(state, args.seed + n)
        rounds[n] = entries(n, rooms, {})

    writer.writerow(HEADER)
    for name in sorted(state):
        writer.writerow([name, 0, "", "", ""])
    for n in sorted(rounds):
        for name, room, seat, rank in rounds[n]:
            writer.writerow([name, n, room, seat, rank])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action in ("pair", "check", "fixture"):
        cmd = commands.add_parser(action, help={
            "pair": "Append one minimum-cost round to a completed CSV",
            "check": "Validate every round and compare it to the policy minimum",
            "fixture": "Generate a roster or a simulated tournament",
        }[action])
        cmd.add_argument("--seed", type=int, default=0)
        cmd.add_argument("--solver", choices=("hungarian", "compact"), default="compact")
        if action == "check":
            cmd.add_argument(
                "--details",
                action="store_true",
                help="team checklist instead of round totals",
            )
            cmd.add_argument(
                "--strict",
                action="store_true",
                help="also fail for legal but non-optimal rounds",
            )
        if action == "fixture":
            cmd.add_argument("--teams", type=int, default=32)
            cmd.add_argument("--rounds", type=int, choices=range(10), default=3)
    lottery = commands.add_parser("sample", help="Sample uniformly among optimal draws (up to 16 teams)")
    lottery.add_argument("--seed", type=int, default=0)
    lottery.add_argument("--method", choices=("subset", "tight", "profile"), default="subset")
    lottery.add_argument("--limit", type=int, default=65536, help="Maximum number of memoized states")
    lottery.add_argument("--format", choices=("csv", "json"), default="csv",
                         help="Return a new tournament CSV or a draw and its exact count")
    chances = commands.add_parser("odds", help="Count optimal draws by promotion, position and opponent")
    chances.add_argument("--limit", type=int, default=65536, help="Maximum number of memoized states")
    args = parser.parse_args()
    sys.stdin.reconfigure(encoding="utf-8-sig", newline="")
    sys.stdout.reconfigure(encoding="utf-8", newline="")
    try:
        code = run(args, sys.stdin, sys.stdout)
        sys.stdout.flush()
        return code or 0
    except (ValueError, csv.Error, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1 if isinstance(exc, InvalidDraw) else 3 if isinstance(exc, OSError) else 2


if __name__ == "__main__":
    sys.exit(main())
