# Does enforcing legal rotations improve remaining-run forecasts?

Freeze before scoring. Reuse [remaining depth](remaining-depth.md) IPL
first-innings panel (2018-26, 592 fixtures, 5,910 active checkpoints
after overs 6-15). Keep its eligibility, labels, as-of histories, annual
earlier-season standardized ridge fits (alpha 100) and scaled resource
offset. Require A RMSE parity within 1e-9. No chase or winner-model use.

- A: unchanged scoreboard/environment.
- N: add nominal bowling reserve. One ticket per unspent over up to
  four per bowler. Draw uniformly without replacement to over 20.
- F: same tickets, conditional on legal full rotations: nobody from
  the last over starts, no consecutive assignments. Compute exact
  marginals; no actual future spells, captain model or skill optimization.

Use the reconstructed active fielding XI through the cutoff. Proxy
pool: already used or at least 60 earlier bowling attempts. If no full
legal rotation exists, expand both models to the active XI; report how
often. Never drop a forecast for insufficient proxy resources. Average
shrunk phase run and wicket residuals, reliability n/(n+100) and already
used indicator over assigned slots, separately for remaining middle
and death overs (16-20). Zero for an empty phase. Report mean shift in
expected allocation (half L1 in overs across bowlers and phases).

Primary F-N and F-A remaining-run MSE: require both upper paired 95%
endpoints below zero and both point changes negative excluding 2026.
Average checkpoints within match, then matches equally. Rebuild with
equal checkpoint weights as sensitivity. Whole-match percentile bootstrap
within season, 10,000 draws, seed 42. Report N-A and checkpoint RMSE
descriptively. Failure means no action pricing from this representation.

## Decision: keep the legal planner, do not price a decision

Plan `6fd867b`. The legal restriction shifted 0.254 expected overs
between bowler/phase cells on average, but failed both primary comparisons.
The fielding pool expanded at one of 5,910 evaluation checkpoints. The
scoreboard RMSE reproduced exactly at stored precision.

| Weight | A RMSE | N RMSE | F RMSE |
| --- | ---: | ---: | ---: |
| Equal match | 20.3993 | 20.3916 | 20.3962 |
| Equal checkpoint | 20.4116 | 20.4035 | 20.4082 |

| MSE change (negative favors first) | Match [95%] | Match excluding 2026 | Checkpoint [95%] |
| --- | ---: | ---: | ---: |
| F-N | +.186 [-.144,+.519] | +.190 | +.189 [-.140,+.522] |
| F-A | -.128 [-5.908,+5.463] | -.875 | -.142 [-5.928,+5.451] |
| N-A | -.314 [-6.149,+5.290] | -1.064 | -.331 [-6.171,+5.281] |

| Completed | A | N | F |
| --- | ---: | ---: | ---: |
| 6 | 25.382 | 25.264 | 25.266 |
| 7 | 24.375 | 24.290 | 24.289 |
| 8 | 23.409 | 23.365 | 23.371 |
| 9 | 21.896 | 21.885 | 21.882 |
| 10 | 20.991 | 20.956 | 20.953 |
| 11 | 19.365 | 19.359 | 19.357 |
| 12 | 18.012 | 18.067 | 18.067 |
| 13 | 17.086 | 17.214 | 17.229 |
| 14 | 15.901 | 16.027 | 16.076 |
| 15 | 14.661 | 14.683 | 14.679 |

### What is exact

With q unspent tickets, each bowler has q ways to be picked. For g
interchangeable bowlers, a transition contributes g times q times
the child count. Sum the marked player's assignments in each phase
over these valid ticket paths, then divide by the count. This conditions
on being able to finish, not just on legality of the next over. It is
not uniform over the named schedules in the tactical planner. Without
the legality condition the expectation is phase length times the
bowler's share of tickets. Both arms use the same shrunk phase histories.

The distribution is a reference, not a forecast of captain preferences.
Availability is inferred, not verified live. Workloads assume a full
innings even when the observed batting side ultimately loses ten wickets.
No inference about the value of saving an individual bowler follows.
Intervals condition on fitted models and repeated development seasons.

Run `python feasible_reserve.py` after `python remaining_depth.py`.
Local `feasible-reserve.json` uses A/N/F and F-N/F-A/N-A order.
