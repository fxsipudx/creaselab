# Which observed T20 player rates repeat?

Descriptive reliability, not a forecast or a claim about intent. Freeze
one primary contrast: IPL lag-one Pearson correlation of a bowler's
boundary rate conceded minus that of credited wicket rate, on identical
player-season pairs. Both rates use legal deliveries. Report a paired
95% percentile interval resampling whole players with all their pairs,
5,000 draws, seed 42. Positive lower endpoint supports greater observed
repeatability, not better causal skill or an optimal decay parameter.

## Design before scoring

- All available regulation attempts in six 20-over, six-ball archives
  through 2026. IPL, CPL, PSL and men's T20Is by match start year
  (PSL pandemic resumptions stay together); BBL and SMAT by first
  year of the competition season label. Exclude partial BBL 2026/27.
  SMAT gaps remain missing. Cross-league identifiers are Cricsheet IDs.
- Within competition and role require 60 legal balls in both seasons,
  exact season-index gaps 1, 2, 3; equal weight per pair. Report counts.
  Boundary = off-bat four or six, not all-run. Wicket = bowler-credited
  dismissal of striker. Also measure 1-3 bat runs per legal nonboundary,
  team dots per legal ball, bowling wides/no-balls per attempt, and
  early (overs 1-6) and late (16-20) share of own legal balls as role
  descriptors, not measures of field restrictions or skill.
- Subtract peer rate within competition, season, innings, phase and
  pre-ball wicket bucket (0-2, 3-5, 6+), excluding the player in that
  role. Back off to season peers for empty cells. Subtract pooled
  long-term venue residual from other players, shrunk by 900 denominator
  observations (venue convention). Negate bowling boundary rate for
  suppression in both years; this does not change correlation. No
  adjustment to usage shares. These retrospective means use complete
  seasons, never feed them into live models.
- Off-season coverage: for IPL returners with 60 legal balls in that
  role in consecutive seasons ending 2018-26, count same-role legal
  balls in the other five archives strictly after the previous IPL's
  final day and completed before the next opener, including zeroes.
  Report median, any, 60+ and 300+. Selection on future participation
  is for description only; missing archives are not evidence of inactivity.
- No player changepoint, half-life fitting, winner or ledger changes.

## Result: separate the components

Local specification `77b3475`. Across 825 IPL consecutive-season pairs
from 220 returning bowlers, the difference in correlations was +.282
(player-cluster 95% interval +.167 to +.389). The primary descriptive
contrast passed. In a post-hoc sensitivity giving each bowler equal
total weight, the correlations were .294 vs .056 instead of .340 vs
.059. Without any context adjustment they were .546 vs .143.

| IPL quantity | Lag 1 | Lag 2 | Lag 3 |
| --- | ---: | ---: | ---: |
| Batting pairs | 866 | 732 | 622 |
| Batting early share | .803 | .756 | .698 |
| Batting late share | .729 | .686 | .643 |
| Batting rotation | .420 | .428 | .414 |
| Batting boundaries | .372 | .306 | .267 |
| Batting team dots | .282 | .300 | .308 |
| Batting credited dismissals | .176 | .210 | .199 |
| Bowling pairs | 825 | 667 | 554 |
| Bowling early share | .750 | .722 | .681 |
| Bowling late share | .651 | .582 | .580 |
| Bowling illegals | .405 | .344 | .303 |
| Bowling boundary suppression | .340 | .328 | .342 |
| Bowling team dots | .253 | .238 | .161 |
| Bowling credited wickets | .059 | .045 | .090 |

Lag 1, descriptive replication across six archives (7,218 matches).
Player pools can overlap across competitions. No pooled inference.

| Competition | Bowling pairs | Boundary suppression | Wickets |
| --- | ---: | ---: | ---: |
| IPL | 825 | .340 | .059 |
| SMAT | 449 | .234 | .077 |
| BBL | 505 | .309 | .084 |
| PSL | 252 | .246 | -.015 |
| CPL | 312 | .419 | -.035 |
| Men's T20Is | 1,953 | .214 | .020 |

### IPL off-season exposure

| Returning role | Season pairs | Median balls | None seen | 60+ | 300+ |
| --- | ---: | ---: | ---: | ---: | ---: |
| Batter | 465 | 111 | 81 | 308 | 69 |
| Bowler | 421 | 114 | 93 | 273 | 57 |

These are observed opportunities, not unique players or a test of whether
outside form transfers. SMAT has only eight matches in the 2024/25
snapshot and none in 2025/26. Several other T20 leagues are absent.

### Interpretation

Rare outcomes are harder to measure. Weak wicket correlation does not
show a lack of bowling skill or justify shrinking wicket ability faster.
Phase shares measure when players were used, not how many balls a captain
will allocate. A rotation event need not change strike. Neither boundary
rate nor credited dismissals identify shot intent or execution. Different
lags select different survivors; some competitions have uneven spacing.
Venue residuals are retrospective peer aggregates; players can indirectly
influence peers' baselines. The bootstrap treats profiles as fixed and
does not model shared matches, common shocks or opponent selection.

[Misra's IPL death-bowling analysis](https://www.cs.columbia.edu/~misra/death-bowling-2026.pdf)
also highlights sample size. Its odd/even season economy splits are not
the same estimand as these consecutive-season component correlations.
The next question is whether prior phase usage predicts actual future
opportunity better than equal shares on the same pre-play roster, not
whether to tune a decay parameter from the correlations.

Run `python -m unittest test_player_persistence` and
`python player_persistence.py` with the six local ZIPs in `eras.FILES`.
Use a fresh `--out` directory on reruns. The default `persistence-results`
contains metrics, input hashes, gap rows (player, later IPL year, balls)
and profile rows (competition, role, ID, season, legal balls, then
`player_persistence.RATES`; ignore the illegal column for batters).
