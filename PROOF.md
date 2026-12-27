# Which lottery is being sampled?

Fix a nonempty roster of distinct team IDs, divisible by four. Fix integer scores, prior pull counts and prior uses of each position. Assume the engine's score adjustment and fewest-prior-pulls rule, no opponent costs and no room restrictions. A seat is (pool, local room number, position). A public outcome forgets local room numbers. This model deliberately has no preferred venue.

## Eligibility

Start with the largest remaining score. Include everyone on it, then fill to a multiple of four from the highest remaining scores, lower prior pull count first within each score. At most three teams enter from below, so each room contains someone at its pool score. This proves that its maximum reconstructs its level even after seats are rearranged.

Order tiers by descending score, then ascending pulls. The sorted list determines all pool sizes and the number of each tier taken, independently of tie permutations. A lower score can be exhausted even before the next pool begins. If a tier is split, its remainder is at the highest remaining score and is wholly included in the very next pool. Thus the sets of pools touched by a tier are singletons or adjacent pairs, with at most one split tier per boundary.

Permit every member of a tier to use the pools touched by that tier. In the first pool the singleton tiers have to enter, and only the split tier can fill its remaining places. This forces its quota. Inductively the incoming remainder at each next pool is fixed in size, its singletons are mandatory, and capacity fixes the outgoing split quota. No quota is needed if the boundary is between tiers. This proves every perfect matching satisfies the priority rule. Conversely a policy-compliant draw has exactly these quotas and uses only permitted edges. The raw permutation check in oracle.py reconstructs maxima, checks sizes and compares every selected team with every remaining team without using this construction.

## Optimal completions

Fix the order of names. For occupied labelled seats S the next name has index |S|. Use base (cost,count) = (0,1) at the full set. For each free allowed j, add its cost to the child's cost at S union {j}. Take the smallest value and sum child counts at that value. Empty or impossible continuations contribute (infinity,0). The alternatives are disjoint and exhaustive by the next seat, so induction proves both quantities. At most 2^n masks and n 2^n edge inspections suffice, ignoring integer bit costs.

A uniform integer from zero to the root count minus one indexes contiguous optimal child blocks. Subtract skipped blocks and recurse on the residual rank. Every optimal labelled assignment has exactly one rank. Equivalently the product of conditional child-count ratios is the reciprocal root count. The proof assumes uniform random integers. Seeded Python Random is reproducible pseudorandomness, unsuitable for an adversarial public lottery.

Independently, Hungarian potentials satisfy u_i + v_j <= c_ij on permitted edges, with a witnessed matching at the dual bound. Any matching's excess over that bound is a sum of nonnegative slacks. Consequently a perfect matching is optimal exactly when every edge is tight. The tight method counts perfect matchings using a zero-price recurrence. Individual tight edges can still lead to zero completions.

For marginal numerators traverse the optimal DAG forward. An arc with a prefixes and k optimal suffixes contributes a*k for that team's seat and, if above its score, promotion. For each previous team already in the destination room in d of those prefixes, the pair receives d*k. Each unordered pair is counted when its later member enters. Prefix occupant counts are packed into separate integer lanes of bit_length(n!) bits. A partial assignment count never exceeds n!, so no addition carries across lanes.

## Profiles

Merge teams with identical allowed edges and costs. Let n_g be group sizes and b_j the capacity in rooms of destination j = (pool,position). Given integer table f with these margins, allocate named teams to destinations in

    product_g n_g! / product_gj f_gj!

ways. Then independently order each destination in b_j! ways. Thus the labelled multiplicity is

    product_g n_g! * product_j b_j! / product_gj f_gj!

and objective is the sum of f_gj times unit costs. Process one profile per step. Remaining total capacity determines the next profile because all sizes are positive. Enumerate bounded rows, keep minimum-cost continuations and weight each by the row multinomial times its child's partition count. The constant product of destination factorials enters only at the root. Sampling a row with that weight and shuffling its names uniformly cancels its multinomial. Independent final column shuffles cancel the remaining factorials. This is uniform on labelled optima. With margins (2,2) in both directions the three tables give 4,16,4 labelled allocations. Uniform table choice gives 1/3,1/3,1/3 instead of 1/6,2/3,1/6.

There are at most product_j (1+b_j) capacity vectors, with potentially many row compositions per vector. Sparse optimization arcs do not imply fast counting. The implementation memoizes counts, never a list of all optimal assignments.

## Forgetting labels and interpreting exposure

Every pool with b distinct rooms admits exactly b! reorderings. No nonidentity reordering fixes a labelled assignment because team IDs are unique. All these reorderings preserve cost and legality. Multiplying across pools gives a constant fibre size, so uniform labelled sampling induces uniform public draws. Reserved venues or a streamed room could invalidate this step. The API refuses supplied constraints.

Conditional on pool and position assignments, independent uniform permutations of each position column place two teams in different positions of the same pool together with probability 1/b. The probability is zero for a shared position or different pools. For Hungarian the initial columns are exchangeable within identical destinations under uniform shuffling. Relabelling within a destination leaves the numeric matrix unchanged and permutes output labels accordingly. Compact already shuffles each column. Both therefore predict the same conditional law under ideal shuffles. A difference surviving reshuffling can arise from the choice of pools or positions. This is separate from whether a particular tied team is promoted.

In ABCD, simultaneously renaming teams and their previous positions preserves the input law and commutes with both algorithms under uniform shuffled inputs. At zero cost the allowed outcomes are derangements. Relabelling acts by conjugation, so equal mass is forced within each cycle type, and the three eligible positions of each team are symmetric. No such symmetry forces equal masses between cycle types. Shuffling rows and columns weights outcomes by preimage size under deterministic tie breaking. Exhaustion measures those sizes. Neither optimizer samples by counting completions.
