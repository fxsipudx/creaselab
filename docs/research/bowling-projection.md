# Bowling allocation D: one historical development test

Keep B and C histories, fallback, annual fitting, match weights and all
observed IPL cells fixed. Reconstruct C for all three phases in each
innings from pre-play inputs before selecting reached phases for scoring.
Verify saved B and C on all reached cells. Batting unchanged.

- Project C's bowling counts (phase share times budget) by minimizing
  generalized KL(D || C) subject to phase budgets, positive entries,
  at most 24 per starter and phase caps 18/24/18. These are marginal
  limits, not an over-by-over schedule. No tuned model parameters.
- Retain the original first-innings budget (earlier-year full matches).
  For second innings use the fraction of actual legal balls bowled by
  starters among previously completed decided IPL chases separately per
  phase, before vs since 2023, times scheduled length. Exclude same-day
  completions. Default to one with no observations. No current substitute
  identity, phase reach, match length or realized count as input. The
  budget assumes full phase length, not an uncensored chase forecast.
- Four gates: all projected innings pass caps and budget checks to 1e-7;
  lower starter bowling phase count RMSE than both B and C on the original
  full first innings; bowling share loss no higher than either on the
  original reached starter cells, equal match weight; both comparisons
  still pass without 2026. Report paired within-year match bootstrap
  intervals for D-C loss and MSE (10,000 draws, seed 42); gates are on
  point estimates. No parameter search, winner changes or live promotion.

## Result: all four development checks passed

Specification `5d6b0cb`. All 7,126 original reached records matched before
projection. Generate unreached phases with zero training/scoring weight:
omitting them before projection would reveal an early finish. All 1,202
innings satisfied the marginal caps and phase sums; 898 changed from C.
The allocation is a full-length scenario, not an estimate of the number
of overs the chase will last. No schedule construction was tested.

| Bowling only | B workload | C lineup | D projected |
| --- | ---: | ---: | ---: |
| Starter share loss, 601 matches | 1.645829 | 1.636585 | 1.633951 |
| First innings share loss | 1.655541 | 1.646001 | 1.642800 |
| Chase share loss | 1.635999 | 1.627107 | 1.625119 |
| Full first innings RMSE, 561 matches | 3.299038 | 3.304471 | 3.265644 |
| Share loss without 2026 | 1.647011 | 1.638063 | 1.635424 |
| RMSE without 2026 | 3.308977 | 3.315196 | 3.278607 |

D minus C share loss was -.002635 nats (95% interval -.003146 to
-.002125), and **MSE** changed by -.255098 squared balls (-.298537 to
-.214050). Both annual differences favored D in each of nine years.
Intervals condition on fits; shared teams and dependence between games
are not resampled. KL projection alone does not guarantee either result:
actual starter totals need not match the predicted budgets, reached
phase shares receive equal weight and squared error is a different loss.

In 2023-26 nonstarters bowled 18/34,256 legal balls in innings one and
4,500/31,906 in innings two. Those pooled totals are diagnostic only.
In those chases, match-mean share loss was 1.580433 for C and 1.579416
for D. D does not identify the incoming player or test a separate
substitution model. A positive share for a part-timer is not evidence
that the team will select them. No match-winner benefit established.

## Reproduce

With the six ZIPs and pinned environment run `python opportunity_study.py`
if the original B/C records are absent, then `python bowling_projection.py`.
Use `--saved PATH` for alternative original records and `--out PATH`
for a fresh output directory. The default `projection-results` contains
the input manifest, metrics and three pre-play bowling rows per innings;
multiply shares by `budget` for counts. `n` and `actual` are labels only.
`python -m unittest test_bowling_projection` includes comparison to an
independent constrained primal solution.
