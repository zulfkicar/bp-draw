# Position Balance Across Nine Rounds

## Comparing the same decisions

I simulated tournaments with 20, 32, 64 and 128 teams. Each team had a fixed strength plus a random change in each round. Teams were ranked by that sum. The simulation gave no advantage to a particular speaking position.

For rounds two to nine, both methods received the same scores and position histories. **Local** picked rooms first and tried every seating in each room. **Joint** could also change who entered a room, as long as the teams followed the same rules for moving up.

| Teams | Local | Joint | Joint better / tied / worse |
|---:|---:|---:|---:|
|20|360|355|4 / 20 / 0|
|32|579|548|12 / 12 / 0|
|64|1161|1088|18 / 6 / 0|
|128|2322|2105|22 / 2 / 0|

The joint method can always choose the local arrangement, so it can’t cost more on the same input. What mattered was how often another arrangement helped: **56 of 96 decisions**. Total cost fell by 7.4%. Larger tournaments contributed more to that total.

## Letting the tournaments play out

I then let each method use its own previous results. A different draw changes who competes, and that can change scores in the next round.

The table averages three tournaments of each size. Each cell reads **local → joint**. “Uneven” counts teams whose most and least common positions differed by more than one appearance. A pull means a team moved up to a higher score group.

| Teams | Uneven R4 | Uneven R9 | Pulled ≥2 | Max pulls | Rematches |
|---:|---:|---:|---:|---:|---:|
|20|4.67 → 4.67|0 → 0|19.33 → 19|7 → 6.67|138.67 → 140.67|
|32|11.33 → 8|1 → 0.33|30.67 → 30.33|6 → 6.33|167 → 155.33|
|64|23 → 13.33|3 → 0.67|27.33 → 24|4.67 → 5|192 → 199|
|128|45.67 → 20|6 → 0.33|14 → 14.33|5.67 → 5.33|198 → 189.33|

With 64 teams, the number with uneven positions fell from 23 to 13.33 after four rounds. But repeat meetings rose from 192 to 199 by the end. The algorithm balances positions for one round at a time. It doesn’t try to minimise repeat opponents.

Run `python benchmark.py` to repeat the simulations with seeds 11, 37 and 83. [Tournament example](WORLDS.md) · [Method](METHODS.md)
