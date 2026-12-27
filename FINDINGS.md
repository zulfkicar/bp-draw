# How a Debate Draw Affects Tied Teams

A good draw avoids giving teams the same speaking positions over and over. But there can be several ways to do that. I compared two pairing algorithms, Hungarian and Compact, with a method that gives every draw with the fewest repeats the same chance.

## Two teams competing for one place

After four rounds, three teams had enough points to be in the top room. Teams 0 and 2 were tied for the last place. Both had six points and had already moved up twice.

I counted how often each team had used its assigned position before and added those counts together. The lowest total was four. Only 10 of the 1,152 possible draws achieved it.

| Team moving up | Ways to seat the top room | Ways to seat the other room | Draws | Chance |
|---|---:|---:|---:|---:|
| Team 0 | 2 | 2 | 4 | 40% |
| Team 2 | 1 | 6 | 6 | 60% |

**The difference comes from the other room.** When Team 2 moves up, only one speaking position in the lower room is fixed. The other three teams can sit in any order, giving six draws.

![The ten possible draws and the chances of moving up](results/promotion.svg)

Flipping a coin between the two teams first would give them equal chances. If we then chose randomly from that team’s best draws, each draw promoting Team 0 would have a 1 in 8 chance. Each draw promoting Team 2 would have a 1 in 12 chance. Both approaches avoid the same number of repeats. They differ in what gets an equal chance.

<details>
<summary>The four rounds leading up to the tie</summary>

| Round | Room | Ranks | Room | Ranks |
|---|---|---|---|---|
| 1 | 3716 | 1243 | 2405 | 1234 |
| 2 | 7234 | 2413 | 1650 | 1432 |
| 3 | 0327 | 1234 | 6541 | 3241 |
| 4 | 1023 | 3421 | 4765 | 3124 |

The room column lists teams in position order. For example, 3716 puts teams 3, 7, 1 and 6 in OG, OO, CG and CO. The ranks in the next column follow the same order.

I found [this example](results/tie72.json) while looking for ties with unequal chances. I kept it separate from the cases used to compare tournament sizes.

Previous moves matter too. In [another example](results/exhibit.json), looking only at scores gave 28 possible draws. After accounting for the teams that had already moved up, only four remained.

</details>

## Four teams changing seats

Start with teams A, B, C and D in the four speaking positions. There are nine ways to change everyone's position. Two pairs can swap, or all four teams can rotate.

I tried all 576 ways to order the teams and positions before running each algorithm. Each team got each of its three possible seats 192 times. But the full draws did not come up equally often.

![How often the nine different seating orders occurred](results/four.svg)

For example, the Hungarian algorithm produced BADC 32 times and BCDA 80 times. If all nine draws were equally likely, each would occur 64 times.

## Comparing the algorithms

In three of the twelve test cases with three previous rounds, the team moving up could change between equally good draws. For each case I chose the first team whose chance could vary and ran each method 10,000 times.

| Case and team | Exact chance | Hungarian | Compact | Equal chance per draw, two runs |
|---|---:|---:|---:|---:|
| 801, team 2 | 33.33% | 25.10% | 24.67% | 33.47%, 34.12% |
| 1602, team 4 | 33.33% | 28.90% | 20.98% | 34.13%, 33.40% |
| 1603, team 2 | 50% | 48.90% | 50.33% | 50.54%, 49.30% |

In [case 801](results/801.json), three teams could move up. Each moved up in four of the twelve best draws. Both algorithms moved Team 6 up almost half the time, even though the exact share was one third.

I also checked which teams met. In [case 1602](results/1602.json), teams 4 and 8 shared a room in one third of the best draws. They met in 42% of Hungarian draws and 58% of Compact draws. In all four 12-team cases, the teams sharing a room never changed.

## Checks on larger tournaments

All 900,160 draws across 30 cases passed the rules checker. I could count the best draws exactly for the 20 cases with up to 16 teams. For the 64-team example and nine rounds from WUDC 2026, I checked that both algorithms produced valid draws at the same cost. I did not calculate exact probabilities for those cases. These checks do not tell us how WUDC chose its draws.

[How to run the comparison](METHODS.md) · [Proof](PROOF.md) · [Allowing one more repeat](COSTS.md) · [Extra cases with multiple rooms](SUPPLEMENT.md)
