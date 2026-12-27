# Allowing one more repeat position

Every time a team gets a speaking position, its cost is the number of times it has held that position before. The draw’s cost is the total for all teams.

In the [eight-team example](FINDINGS.md), the lowest cost was four. Allowing a cost of five gave us **58 possible draws instead of 10**, without changing the rules for who could move up.

| Allowed cost | Team 0 moves up | Team 2 moves up | Draws | Team 0’s chance |
|---|---:|---:|---:|---:|
| 4 | 4 | 6 | 10 | 40% |
| 5 | 24 | 24 | 48 | 50% |
| 4 or 5 | 28 | 30 | 58 | 48.28% |

The gap shrinks because the extra 48 draws split evenly between the teams. But if the aim is to give each team a 50% chance, there’s a simpler option here: flip a coin first, then pick one of the best draws for that team. The cost stays at four.

In the other 12 cases with three previous rounds, allowing one extra repeat gave five to ten times as many draws. That doesn’t guarantee more equal chances. In a first round, every draw already costs zero.

## Checking the counts

I used [Ryser’s formula](https://www.wisdom.weizmann.ac.il/~feige/Algs2014/lecture12permanent.pdf#page=2) to count draws independently of the pairing code. Each possible team and position gets a weight of $x^c$, where $c$ is its cost. An illegal assignment gets zero. Multiplying the weights for a draw adds the costs in the exponent. Summing over all assignments gives a polynomial whose coefficients count draws at each cost.

The code uses an integer base larger than $n!$ to keep those counts separate. It also removes duplicates that differ only in room numbers. For up to eight teams it checks the answers by trying every seating order.

Run `python cost_spectrum.py` to rebuild the [summary](results/cost_budget.csv) and [counts at every cost](results/cost_spectrum.csv). This check does not change the draws that BP Draw returns.
