# BP Draw: Pairing Teams in British Parliamentary Debate

A British Parliamentary debate has four teams, each in a different speaking position. Organisers try to put teams on similar scores together and give them a mix of positions over the tournament. These goals can conflict. If the top score group has only three teams, the choice of a fourth team from the group below can force someone to repeat a position.

I built BP Draw to choose rooms and speaking positions together. In 96 simulated rounds, this reduced the cost of repeating positions by **7.4%** compared with filling the rooms first. I then looked at a different question: when several draws are equally good, what happens to two teams tied for the last place in the top room?

[Run a round](#run-a-round) · [Tournament format](METHODS.md#tournament-file) · [Counting optimal draws](FINDINGS.md)

## Choosing rooms and positions together

A team pays one point of **cost** for each previous appearance in its assigned position. This cost is separate from tournament points. For instance, T003 opened for the government in round one. Moving it to Closing Government (CG) costs zero.

![Eight teams and eight seats. The highlighted assignments give every team a new position. Dashes mark seats outside the allowed score group.](round-two.svg)

The [main solver](compact.py) groups teams with identical options and uses minimum-cost flow to assign positions. A second [Hungarian solver](bpdraw.py) works with individual teams and seats. Both minimise the total cost for the next round.

| Check | Result |
|---|---|
| [96 simulated rounds](BENCHMARK.md) | Choosing rooms and positions together reduced total cost from 4,422 to 4,096 (7.4%) compared with choosing rooms first. It improved 56 rounds and tied in 40. |
| [Nine WUDC 2026 rounds](WORLDS.md) | Both solvers found the same minimum in every round, with 320–324 teams. Two recorded draws cost less because they fell outside the promotion or score-group rules used here. |

Balancing positions does not guarantee fewer repeat opponents. In the 64-team simulations, repeat meetings increased from 192 to 199 on average.

## When two tied teams have different chances

In [one eight-team tournament](tie.csv), teams T00 and T02 both had six points and had moved up twice. One had to join the top room. Of 1,152 legal draws, only ten had the minimum cost of four. **Four moved T00 up and six moved T02 up.** The difference came from the number of ways to seat the *other* room.

| Team moving up | Ways to seat the top room | Ways to seat the other room | Minimum-cost draws |
|---|---:|---:|---:|
| T00 | 2 | 2 | 4 |
| T02 | 1 | 6 | 6 |

When T02 moves up, three seats in the other room can be filled in any order. That gives six ways to complete the draw. If we sample the ten draws uniformly, T02 moves up 60% of the time. Flipping a coin between the teams first would answer a different question.

![A coin flip between two teams gives each a 50 percent chance but unequal chances to the ten draws. Choosing uniformly among draws gives the teams 40 and 60 percent.](method.svg)

## Run a round

With Python 3.13, run this from the repository directory. No packages are required.

```sh
python engine.py fixture --teams 8 --rounds 1 --seed 7 | python engine.py pair --seed 7 | python engine.py check --strict --seed 7
```

This generates one completed round, adds a second and checks both. In round two, all eight teams change positions. To use your own results, follow the [CSV format](METHODS.md#tournament-file) in [example.csv](example.csv). For a single portable file, run `python bundle.py` and use `python bpdraw.pyz` in place of `python engine.py`.

To count the draws or take a sample, run:

```sh
python engine.py odds < tie.csv
python engine.py sample --seed 7 --format json < tie.csv
```

In PowerShell use `Get-Content -Raw tie.csv | python engine.py odds`. Divide each team's `promoted` count by `draws` for its probability. The output also counts speaking positions and shared rooms.

Use `pair` for large fields. It finds a minimum, but its tie breaks do not give every draw equal probability. The exact `odds` and `sample` commands work with up to 16 teams.

[Usage and algorithms](METHODS.md) · [Draw probabilities](FINDINGS.md) · [Counting proof](PROOF.md) · [What one more repeat changes](COSTS.md)
