# Running BP Draw

## Run a draw

```sh
python engine.py fixture --teams 8 --rounds 1 --seed 7 | python engine.py pair --seed 7 | python engine.py check --seed 7
```

This generates a tournament with one completed round, proposes round two and checks both rounds. To start with the supplied [example](example.csv), on PowerShell:

```powershell
Get-Content -Raw example.csv | python engine.py pair --seed 7 | python engine.py check --details --seed 7
```

On a Unix shell use `python engine.py pair --seed 7 < example.csv`. To use your own roster, replace the example rows with one registration per team. Save the proposed round in a **new** file, fill the last column with results, and use that as the next input.

| Command | Output |
|---|---|
| `fixture --teams 64 --rounds 0` | A starting roster. A positive number of rounds includes seeded test results. |
| `pair` | Existing tournament plus one pending round, with OG, OO, CG and CO assigned. |
| `sample` | Append a draw chosen uniformly from all minimum-cost draws. Use `--format json` for one round and its counts. |
| `odds` | Exact counts for each team moving up, each seat and each pair sharing a room. |
| `check` | Observed cost, policy minimum, whether pull priority and optimality hold, and whether the seed reproduces the seats. |
| `check --details` | Team-level checklist: before-round points, adjusted pool, promotion, prior pulls, position counts, assigned seat, its cost and the team's own minimum before constraints. |
| `check --strict` | Return 1 for non-optimal rounds as well as invalid draws. Still reports legal non-optimal rounds. |

For `pair`, `check` and `fixture`, use `--solver compact` (default) or `--solver hungarian`. Keep the same solver, seed, team identifiers and Python version for exact replay. Different optima need not have identical seats. To distribute only the engine, run `python bundle.py` and replace `python engine.py` with `python bpdraw.pyz` anywhere. No installation. Use a new filename as an argument to bundle.py if one already exists.

## Tournament file

UTF-8 CSV on stdin and stdout (PowerShell 7 or another UTF-8 shell for non-ASCII names). Use stable, case-sensitive team codes. Quote commas using normal CSV rules.

```csv
Team,Round,Room,Position,Rank
T001,0,,,
```

Register every team once in round 0 (positive multiple of four). Then supply one row per team per round, positive integer rooms, one OG/OO/CG/CO per room. Ranks 1–4 award 3/2/1/0 points. Only the last round may be entirely unranked.

- `fixture --teams N --rounds R` writes a synthetic tournament (defaults 32, 3). Use R=0 for roster only.
- `pair` validates completed history and emits the whole file plus one unranked round. Fill ranks before pairing again.
- `check` replays the supplied history, not a replacement history. With default settings, exit 0 means the file, results and score groups are valid. FewestPulls tests the optional promotion policy. PolicyOptimal also requires cost equal to the certified policy minimum. SeedMatch compares actual seat tuples ignoring room numbering. A different legal draw need not match or be optimal. Randomness itself cannot be checked from one output.

`fixture`, `pair` and `check` use the seed (default 0) plus the round number. `sample` uses the seed directly. `odds` is deterministic. Record seed and Python version separately. Exit 1: invalid draw/results or unavailable next round. 2: argument, CSV or roster error, or a refused exact calculation. 3: stream I/O failure. Diagnostics go to stderr; never redirect over the input file.

Library: [bpdraw.py](bpdraw.py) exposes `state = {name: Team() for name in names}`, `rooms, bound = pair(state, seed)`, `cost, priority = check(state, rooms)` and `advance(state, rooms, ranks)`. Rooms are ordered OG/OO/CG/CO. Only advance mutates state, after validating a team-to-rank dictionary. Import pair from compact.py to use the compact solver.

## Algorithm

An assignment costs one point for every previous use of that speaking position by the same team. For example, assigning a team Opening Government for the third time costs two. The aim is to minimise the total across the current round.

[WUDC Constitution](https://www.worlddebating.org/constitution) ([live text](https://docs.google.com/document/d/19Hk8imODwOIr6zLCUUwqpAhSamoSqmL0ZdoeemY_XD0/edit), consulted 26 December 2026), §§34–36: random opening, then descending team-point pools through round nine. The rules here give priority to the fewest previous promotions when filling a room from the next score group. The model uses team points, past promotions and positions. It assumes a fixed roster and does not use speaker marks, institutions or previous opponents.

```text
Order by descending points, then ascending prior promotions.
Take the highest remaining score group; extend to the next multiple
of four from the next scores in order. Repeat until empty.
Allow each tied (points, promotions) tier in every pool it touches.
For the Hungarian solver, shuffle team rows and seat columns.
Minimise the cost of the assignment.
Verify the dual bound, undo column shuffle and emit rooms.
```

A tier is a group of teams tied on both score and number of previous promotions. At most one tier can split between adjacent score groups. Higher tiers must be above it and lower ones below, so capacity forces the split without predetermining identities. Scarce lower groups are exhausted in score order. Pull-ups can sit anywhere in their adjusted pool. With all costs zero in round one, independent shuffles randomise teams and positions.

Cost is the sum of each team's prior uses of its new position: the increase in the sum of binomial(count, 2) over all team-position counts. This is our balance criterion, not a mandated formula. The Hungarian solver returns integer row and column prices. Their sum bounds every matching below because each eligible edge costs at least its two prices combined. Equality on all selected edges certifies a **single-round** optimum. Time O(n³), space O(n²); certificate verification O(n²).

[Tabbycat 2.12.0](https://tabbycat.readthedocs.io/en/v2.12.0/features/draw-generation-bp.html) also uses [preshuffled assignment](https://github.com/TabbycatDebate/tabbycat/blob/v2.12.0/tabbycat/draw/generator/bphungarian.py). We use hard promotion eligibility rather than a finite pull-up penalty, and no entropy cost or claim of identical draws. [BBP Pairings](https://github.com/BieremaBoyzProgramming/bbpPairings) informed the pair/check/fixture interface only.

## Compressing the assignment

Imagine 20 teams have exactly the same scores, history of positions and options for moving up. The solver doesn’t need 20 rows for them. It needs to know how many of those teams to send to each position.

In the flow model, a group of interchangeable teams is a supplier. A position in a score group is a destination. If there are three rooms at that score, the destination needs three teams. The cost of sending one team is the number of times it has held that position.

Every feasible seating induces an integral flow of the same cost. Conversely, expand each integral flow by taking the required number of teams from every supplier. Shuffle the occupants of each destination, then zip the four position columns into rooms. Since the objective and eligibility do not depend on who else is in a room, this recovers a legal seating without changing the cost. The equivalence would fail for pairwise clash costs.

[compact.py](compact.py) uses shortest augmenting paths with reduced costs. Each path sends its bottleneck capacity, sometimes seating many teams at once. Nonnegative reduced costs on every residual arc certify the absence of an improving cycle. For V vertices, E arcs and A augmentations, the flow phase takes O(A E log V) time and O(V + E) space, with A no larger than the number of teams. It also stores the roster. The opening field reduces to a single supplier and four destinations. Seeds vary tied solutions; neither solver claims to sample all optima uniformly.

## Reproduce the pairing results

- [Position balance and rematches](BENCHMARK.md): `python benchmark.py`. Better rotation did not always mean fewer repeat opponents.
- [Public results replay and runtime](WORLDS.md): `python worlds.py --reference` and `python scale.py`. The public roster changes, so this is a reconstruction, not a ruling on the tournament.
- `python -m unittest -v`: exhaustive small fields, independent score cuts, certificate failures, simulated histories, unusual brackets, CSV validation, isolated zipapp and alternate legal draws.

## Choosing a draw at random

At each step the sampler counts how many of the best draws are still possible after each choice. If one choice leaves four draws and another leaves six, it picks them with probabilities 4/10 and 6/10. This gives every minimum-cost draw the same chance.

The three methods count the same draws in different ways. `subset` keeps track of which teams already have seats. `tight` uses only assignments that can meet the minimum cost. `profile` groups teams with the same options and costs. See the [proof](PROOF.md) for the counting rules.

`sample --format json` includes the cost (`objective`), the count with room numbers (`labelled`) and the count ignoring room numbers within each score group (`canonical`). Use the same seed to repeat a sample. Both exact commands require completed rounds with the specified promotion priority. They stop at 16 teams, 65,536 saved states or a 60-second time limit. No approximate answers are substituted. For example, `Get-Content -Raw example.csv | python engine.py sample --limit 2` stops with exit code 2 instead of returning a partial draw.

For example, with the supplied [tie](tie.csv):

```powershell
Get-Content -Raw tie.csv | python engine.py odds
Get-Content -Raw tie.csv | python engine.py sample --method tight --format json --seed 7
Get-Content -Raw example.csv | python engine.py sample --seed 7 | python engine.py check --strict
```

In the first command, `draws` is 10. Under `teams.T00`, the value of `promoted` is 4. Divide by 10 to get the 40% chance. The four position counts for a team sum to 10. Its counts for sharing a room sum to 30 because each team sees three other teams per draw. Counts ignore room numbers within a score group.

The last command samples from 64 optimal draws on a different history. `SeedMatch` can be false while `PolicyOptimal` is true: the checker compares with the selected solver, not the sampler.

## Reproduce the sampling results

Run `python report.py --archive wudc2026.json` to check the saved results and rebuild their summaries or `python figures.py` to redraw the two charts. To repeat the small simulations, run these in order. They replace the corresponding files in [results](results/).

```powershell
python audit.py small
python report.py
```

The [four-team figure](results/four.svg) counts all [576 input orders](results/orders.csv) for each algorithm. The [promotion figure](results/promotion.svg) compares [10,000 draws per row](results/events.csv) with exact counts. Its [95% Wilson intervals](https://doi.org/10.1214/ss/1009213286) show variation from repeating the draw for the same teams, not from changing tournaments.

The large cases use a synthetic 64-team history and the [published WUDC 2026 results](https://wudc2026.calicotab.com/open/results/round/1/?view=debate). For each round I used the teams present and their earlier positions. I counted a team as moving up when it entered a room with a higher score than its own.

The large replay uses the included [nine-round file](wudc2026.json) (SHA-256 `58b9c415018e3cc877609aa60a3df1345ff49396b6c56a90af60c454f59ed44e`).

To rerun the large simulations and replace their results:

```powershell
python audit.py large --archive wudc2026.json
python report.py --archive wudc2026.json
```

## Results and references

- [All runs](results/summary.csv) · [Time and memory](results/resources.csv) · [One complete example](results/801.json)
- [Differences by team and position](results/gaps.csv) · [Average differences](results/paired.csv) · [Results by field size](results/by_size.csv)
- [Study plan](DESIGN.md) · [Extra room checks](SUPPLEMENT.md) · [Independent count by cost](COSTS.md)
- [Tabbycat’s BP draw rules](https://tabbycat.readthedocs.io/en/v2.12.0/features/draw-generation-bp.html) describe tournament pairing. BP Draw uses its own simpler rules.
- [Roberts and Rosenthal](https://arxiv.org/abs/2205.06578) study a similar random draw problem in football.
