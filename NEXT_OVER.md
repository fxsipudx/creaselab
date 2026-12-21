# Next-over experiment

Development only. At the end of recorded regulation overs 6-19, conditional
on another over starting, predict its first bowler. Candidates are earlier
bowlers with fewer than four distinct overs who did not participate in the
last over, plus OTHER (including unseen or exceptional picks). No current
roster, next batter, revised target or subsequent substitution as input.
Assume first total plus one and 120 balls; keep partial overs.

Primary: IPL 2018-26, refit on earlier calendar years only. Compare
match-averaged categorical log loss of two conditional logistic models.
Rotation uses spell count, return after one intervening over, historical
phase use and a stage-dependent OTHER option. Add rest, current economy,
wickets, historical role specialization, over-specific usage and historical
pair information. Require delta <= -.005 with upper paired 95% interval
below zero (10,000 whole-match resamples within years, seed 42). Replicate
separately in BBL, CPL, PSL and SMAT. No change to the winner model.

Secondary: runs charged to the starting bowler in that over (RMSE) and
any bowler-credited wicket (binary log loss). Compare state including
current pair progression, then add candidate history, then past encounters
against surviving batters. Fit conditional on chosen category in training
only. Sum predictions over the full predicted choice distribution at test.
Also compare weighting by simple rotation vs enhanced choice and report
an announced-category diagnostic separately. These are not causal effects.

## Development results

| League | Games | Overs | Rotation accuracy | Enhanced accuracy | Enhanced minus rotation log loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| IPL | 605 | 16,132 | 45.74% | 50.12% | -.07197 |
| BBL | 464 | 11,914 | 33.14% | 39.29% | -.06773 |
| PSL | 310 | 8,115 | 47.83% | 50.62% | -.07225 |
| CPL | 297 | 7,668 | 45.75% | 48.68% | -.06854 |
| SMAT | 739 | 18,916 | 51.06% | 53.70% | -.05886 |

Games include no-results with observed overs. IPL loss 1.28630 to
1.21433, paired interval for difference [-.07756,-.06654]. The primary
screen passed; log loss improved every evaluated year in each archive.
Top probability averaged 51.73% vs 50.12% correct. Correct named
top picks (OTHER never credited) rose from 35.72% to 39.54% of all
decisions, and from 42.85% to 48.92% in overs 16-20 (latter per over
rather than per match). Enhanced without encounters scored 1.21522.

| IPL forecast | Charged runs RMSE | Credited wicket log loss |
| --- | ---: | ---: |
| State and batting progression | 4.64049 | .578390 |
| Bowler features without encounters | 4.63242 | .578729 |
| Add encounters, original rotation weights | 4.62900 | .578334 |
| Add encounters, enhanced weights | 4.63092 | .578449 |
| Given true category (diagnostic only) | 4.61763 | .578640 |

Enhanced vs state paired MSE difference -.08867 [-.13003,-.04747]
but only .00956 runs RMSE improvement. Wicket loss difference +.000059
[-.000337,+.000446]. Better bowler selection did not beat simpler
weighting for either outcome. The models estimate observed partial
spells, not counterfactual full overs or optimal captaincy. OTHER pools
multiple identities; historic encounters combine both surviving batters
and are not adjusted causal head-to-head effects. No ledger integration.

Run `python -m unittest test_over` and `python over_study.py --league ipl`
with the local Cricsheet archive and pinned requirements. Repeat with
`bbl`, `psl`, `cpl`, `sma`. Each run creates fresh `over-results/<league>`
predictions and metrics. Choice arrays follow sorted earlier eligible
Cricsheet IDs, OTHER last. Losses average within each match first.
