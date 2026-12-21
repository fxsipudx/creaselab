# If this bowler starts the next over

Development plan before scoring. Predict the next observed over, including
extras and early finishes, not six hypothetical legal balls. Condition on
the starting bowler and the two known survivors of the preceding over.
Do not infer an incoming batter or the next striker from future deliveries.
Score overs 7-20 in both regulation innings, excluding revised/short
matches, irregular prefixes and unknown pairs. Retain split overs under
their starter. No winner or selection model changes.

Compare three nested designs: state including current pair experience;
add league-specific prior batter and bowler scoring and dismissal histories;
add direct pair history. Use per-attempt rates shrunk toward league means
with 100 prior attempts per role and 60 per pairing. Standardized Ridge
(alpha 100) for runs, logistic (C=.01) for dismissal. Also estimate each
survivor's runs off the bat and dismissal probability over that over,
including non-facing outcomes. No batting order or style metadata.

Fit each league annually on previous years only, score 2018-26 with
strict pre-day histories. Require at least 60 prior league attempts for
each of the two batters and the bowler to show a scenario. Compare on
identical supported actual selections. Primary: match-mean team run MSE
and any dismissal log loss, equal matches; secondary: batter equivalents.
Report 95% paired whole-match bootstrap intervals within league/year.
Require both primary upper endpoints below zero versus the preceding
design before considering advancement. Unplayed alternatives remain
unvalidated, not rankings. For replay, show uncertainty from refitting on
resampled training matches with fixed player histories. No threshold tuning.

## Result: individual histories help; direct encounters do not advance

Plan `6ae41d1`. The first innings and chase share a model per competition.
Every role rate uses bowler charges and credited wickets per attempt,
including extras, centered on the prior league mean. These are historical
features, not labels. All prior regulation records contribute histories;
only matches with a standard recorded 20-over target and no result method
enter the forecast panel. Train on eligible prior years, including players
with thin histories; apply the 60-attempt threshold at prediction time.
SMAT before 2022 lacks recorded targets, so 556 supported 2022 rows had
no preceding training sample and were withheld. No reconstruction from
later data. The 2025 SMAT archive gap remains.

| League | Scored / eligible overs | Matches scored | Role minus state: team run MSE | Any dismissal log loss | Both pass |
| --- | ---: | ---: | ---: | ---: | --- |
| IPL | 11,478 / 15,128 | 592 | -.42423 | -.001595 | yes |
| BBL | 7,569 / 10,738 | 426 | -.16754 | -.000643 | no |
| CPL | 4,102 / 6,859 | 272 | -.55322 | -.001614 | yes |
| PSL | 4,096 / 7,561 | 298 | -.13217 | +.000821 | no |
| SMAT | 1,275 / 5,324 | 148 | -.92162 | -.001865 | no |
| Combined | 28,520 / 45,610 | 1,736 | -.37372 | -.000973 | yes |

Pooled paired 95% intervals: team MSE [-.46273, -.28863], team dismissal
log loss [-.001735, -.000235]. Team RMSE only moves from 4.50 to 4.46
runs. Individual batter MSE changes by -.12694 [-.15610, -.09792] and
dismissal log loss by -.001151 [-.001655, -.000657]. Both individual
endpoints clear zero in IPL but not in every other league.

Adding direct encounters to role histories fails the joint gate in every
league. Pooled team changes are +.02027 MSE [-.00943, +.05176] and
+.000906 dismissal loss [+.000186, +.001609]. Use role estimates for
research, not a head-to-head adjustment or a recommendation. The additive
model can describe the batters and proposed bowler together, but its run
effect for changing bowlers does not depend on the identities of the
batters. We have not demonstrated a special matchup advantage.

## Final replay: SRH 70/2 after nine overs

Both known survivors: Williamson (23 balls faced), Shakib (2). The pool
is deliberately limited to the six bowlers already observed. Jadeja was
blocked. All other five allowed a full legal rotation. No later spell,
next striker or outcome is supplied. Fit through 2017-05-21, histories
through 2018-05-25. Estimates are for the next over only.

| Starter | Team runs (95% fit interval) | Any dismissal | Williamson runs | Shakib runs | Prior attempts vs Williamson / Shakib | Quota after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bravo | 7.34 (7.07-7.60) | 19.5% | 3.78 | 3.04 | 14 / 23 | 2 |
| Chahar | 6.95 (6.69-7.22) | 19.6% | 3.59 | 2.86 | 24 / 9 | 0 |
| Ngidi | 6.39 (6.09-6.69) | 20.0% | 3.35 | 2.61 | 4 / 0 | 1 |
| Karn Sharma | 7.10 (6.85-7.36) | 19.6% | 3.67 | 2.93 | 8 / 7 | 2 |
| Thakur | 7.52 (7.26-7.79) | 19.3% | 3.86 | 3.12 | 24 / 4 | 2 |

Chahar actually conceded three: Williamson two, Shakib one, no wicket.
Separate regressions need not sum; team runs include extras and possible
new batters. Any dismissal includes run-outs, not just bowler wickets.
Fit intervals come from 300 training-match resamples, seed 42. They omit
player-history uncertainty, outcome variation, selection bias and hidden
conditions. They are **not** ranges for the actual score. The comparison
does not value future overs. No prospective, causal or optimality claim.

## Reproduction and input

```sh
python scenario_study.py
python over_scenarios.py --final
python over_scenarios.py --input situation.json
```

Use local `<league>_json.zip` archives and pinned dependencies. The study
writes `scenario-metrics.json`; arrays follow state, roles, direct for
scores and adjacent changes for contrasts. Columns are team MSE, team
dismissal log loss, batter MSE and batter dismissal log loss. Intervals
use 10,000 whole-match draws within year and league, seed 42.

Custom input is a JSON object with `league`, local `date`, `limit: 120`,
`adjusted: false`, `target` (null first innings, integer chase), `eligible`
(operator-confirmed IDs including unused options), optional `cannot_bowl`,
`surge` and `penalty_outside` per [tactics](../tactics.md). `prefix` is an
array of 6-19 completed overs, each an array of Cricsheet deliveries with
IDs replacing names in `bowler`, `batter`, `non_striker` and `player_out`.
Use only uninterrupted regulation innings without separate penalty runs.
No final-ball replacement is guessed. The CLI refits offline, pools field
conditions and reports null for unsupported choices. This is not the
portable live inference path.
