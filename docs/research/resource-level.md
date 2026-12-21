# Resource level only: one IPL development diagnostic

Does updating the scoring level of the annual resource table improve
remaining-run estimates and v1 winner forecasts? This is retrospective:
the 2023-26 mismatch motivated the test. It cannot promote a model.

- A: frozen scoreboard v1, verified against saved IPL predictions.
- B: use the identical prior-calendar-year resource table V, multiplied
  in full by `par / V[120,0]` before calling v1 design. No changes to
  relative shape, transition weights, player features or ratings. Absolute
  wicket costs scale too. This tests level plus its update cadence.
- Use v2 par: last 100 decided, no-method matches with 20-over targets,
  target minus one, earlier completion dates only, stable archive order
  within completion date, mean of available scores or 160 when empty.
  Apply to training rows at their own dates too. Never refresh within a day.
- Primary: v1 match-weighted natural log loss, IPL 2018-26, identical
  reached checkpoints, labels, nominal targets, annual refits and penalty.
  B minus A via scoreboard.compare (10,000 paired within-year whole-match
  resamples, seed 42). Keep void records unscored.
- Mechanism: first-innings additional runs after 36/60/90 legal balls,
  actual innings total minus checkpoint score versus table at balls left
  and wickets lost. Use completed first innings accepted by transitions,
  including early all-outs at reached checkpoints. Root of mean within-
  match MSE across matches. No chase RMSE: actual successful chases stop.
  This outcome-specific filter must never restrict winner evaluation.
- A promising joint result requires lower RMSE and lower primary loss.
  Separately report the existing -0.005 nat and upper endpoint below zero
  screen. Annual and checkpoint splits descriptive only. No second variant,
  parameter search or change to the frozen protocol or ledger.

## Result: promising mechanism, no promotion

Local specification `31496ca`. On 601 decided IPL games, B minus A was
-0.004738 nats, 95% paired interval [-0.010578, +0.001090]. Both point
estimates improved, but neither the margin nor the interval screen passed.
The 14 void checkpoints remain unscored. All 4,171 v1 records and all
training design rows were checked against v1.

| Measure | v1 | Scaled |
| --- | ---: | ---: |
| Primary match-weighted winner loss | .543724 | .538986 |
| Remaining-run RMSE, 1,775 states in 592 games | 21.981 | 20.767 |
| First 6 loss | .663641 | .664089 |
| First 10 | .641322 | .638151 |
| First 15 | .614177 | .606325 |
| Break | .598764 | .581733 |
| Chase 6 | .501346 | .496515 |
| Chase 10 | .456860 | .454663 |
| Chase 15 | .339309 | .341044 |

| Year | Winner loss B-A | Remaining-run RMSE A | RMSE B |
| --- | ---: | ---: | ---: |
| 2018 | -.002181 | 22.22 | 22.13 |
| 2019 | -.004662 | 21.03 | 21.01 |
| 2020 | +.004443 | 17.75 | 17.61 |
| 2021 | +.001489 | 21.96 | 22.04 |
| 2022 | +.002954 | 19.87 | 20.16 |
| 2023 | +.001491 | 21.25 | 20.14 |
| 2024 | -.006910 | 25.80 | 22.23 |
| 2025 | -.007446 | 22.24 | 20.00 |
| 2026 | -.028847 | 24.17 | 21.28 |

Post-hoc sensitivity: excluding 2026 the winner delta shrinks to -.001405.
On the 520 original eligible 2018-25 breaks in `evidence/winners.csv`,
v1 .583702, scaled .574552, simple rolling par .576525. No separate
winner claim. The first 2023 game used 166.13 par, not that year's
eventual average. Neither the timing nor the magnitude of a future
change is known, and these results do not identify a causal rule effect.

## Reproduce

From the repository root with the original IPL archive, run
`python scoreboard.py --league ipl` only if the frozen predictions are
absent. Run `python resource_level.py` for a fresh `resource-level-results`
directory or pass `--out` with a new path. `predictions.json` retains
`through` for annual fits and `par_through` for the latest par observation.
`remaining.json` is a separate first-innings diagnostic. No prospective
forecast or alternative calibration of the continuous curve is involved.
