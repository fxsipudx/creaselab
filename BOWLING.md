# Live bowling reserve: development protocol

Question: does the resource left among bowlers already used improve
the frozen v1 first-side win probability? First test the existing
logistic model with versus without reserve features, IPL 2018-26, all
seven v1 checkpoints, same match-weighted log loss, year splits and
paired interval as INPLAY.md. Keep zero extras at the break. Use the
same -0.005 and upper endpoint below zero screen; no live promotion.

Diagnostics, not more primary tests: (1) retain the same observed
bowlers but give them equal nominal capacity, (2) fit CatBoost with
and without reserve features on the identical design, 100 trees,
depth 4, rate .05, seed 42. No tuning on replay. Run the four other
domestic archives separately. Report timing and late-chase sensitivity.

At legal balls 36, 60, 90 use the current innings only. Count each
distinct over a bowler participated in once, including split overs.
Four less that count is a nominal upper bound, not a verified plan.
Use only earlier completed dates for decayed phase workloads and
adjusted bowling skill. Allocate capacity proportionally to prior
phase use with smoothing; cap total represented overs at the remaining
phase length and treat uncovered capacity as neutral. The unknown
bench, injuries, changed limits, and actual captain choices are not
observed. Do not use future lineups, next bowler or eventual spells.

## Development results

| League | Matches | Logistic | + reserve | CatBoost | + reserve |
| --- | ---: | ---: | ---: | ---: | ---: |
| IPL | 601 | .543724 | .544773 | .547739 | .547595 |
| BBL | 457 | .522132 | .523886 | .530259 | .529107 |
| PSL | 308 | .529321 | .536300 | .537550 | .544790 |
| CPL | 296 | .547762 | .551798 | .546227 | .550535 |
| SMAT | 741 | .464172 | .462665 | .479134 | .477386 |

No primary pass. IPL reserve minus scoreboard +.001049 (paired 95%
interval [-.000834,+.002905]), worse in six of nine years. Reserve
minus equal capacity +.000189 [-.000459,+.000836]. In CatBoost the
increment was -.000144 [-.001853,+.001596]. At chase 15, descriptive
losses were .339309/.339516 and .345094/.341921 respectively.
Neither an architecture ceiling nor absence of a bowling effect follows.
The interval conditions on seasons and does not model dependence across
matches. Retain v1. This study does not measure batter-versus-bowler bias.

Post-hoc coverage diagnostic only: of 31,416 regulation legal deliveries
after ball 90 in IPL 2018-26 (including void games), 21,776, 28,378 and
30,608 came from bowlers seen by balls 36, 60 and 90 respectively.
Identity coverage is not allocation accuracy. The heuristic assigns
death overs before middle overs, weights each phase by decayed attempts
plus 30, then averages skill and count/(count+100) over the phase length.
It cannot enforce consecutive-over restrictions or identify available
substitutes. Four signed inputs share coefficients across checkpoints.

## Reproduction

Use the pinned dependencies plus `catboost==1.2.8`. First create the
frozen `scoreboard-results` as in REPRODUCE.md, then run:

```sh
python -m unittest test_bowling_reserve
for league in ipl bbl psl cpl sma; do
  python bowling_reserve.py --league "$league"
done
```

Each run checks exact baseline reproduction and creates a fresh
`bowling-results/<league>` with paired forecasts and metrics.
