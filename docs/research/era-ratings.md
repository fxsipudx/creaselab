# Do more recent scoring baselines make player ratings more predictive?

One retrospective IPL delivery diagnostic, not a winner-model selection
test. Multiple scoring eras are possible. Do not choose breakpoints from
results or estimate different player aging curves.

## Specification before scoring

- A: unmodified `cricket.Ratings`. B: before each completed match update,
  decay all context sums and counts since the previous completion by
  `2 ** (-elapsed_days / 730)` (the venue study convention). Keep the
  same averaging, priors, five-run wicket price, opposition adjustment,
  365-day player decay and 100-attempt player shrinkage. This is gradual
  adaptation, not immediate knowledge of a rule change.
- Match-day player estimates use only matches finished on earlier dates.
  Use the known striker and bowler before each regulation attempt, including
  illegal balls and play in undecided matches. Keep strict end-date
  release, stable ordering for ties and no within-match rating updates
  for forecasts. No final target, eventual XI or scorecard batting order.
- Identical features: innings x phase, pre-ball wicket bucket (0-2, 3-5,
  6-8, 9+), log(1 + balls faced), log(1 + decayed phase exposure) for
  both players and the two current-phase adjusted ratings. Only those
  last two columns vary. Use the existing six event classes, standardized
  multinomial logistic regression (C=.01), fit each calendar year on
  the preceding six years. Score 2018-26. No tuning.
- Primary: average natural log loss within each match, then across
  matches. Report B minus A with 10,000 paired match resamples within
  years (seed 42). Advance to a separate opportunity study only if the
  upper 95% endpoint is below zero and the delta stays negative leaving
  out any one evaluation year. No automatic live adoption.
- Descriptive checks: yearly differences and mean delivery-value error
  during rating updates in standard first innings admitted by
  `resource_value.transitions`. Historical calibration of the context
  alone is not evidence of better player forecasts. Do not filter the
  primary observations by that diagnostic.

## Decision: keep the original ratings

Local specification `50df8e8`. On 145,178 attempts across 607 IPL matches
with recorded play, A scored 1.386370 and B 1.386579. B minus A was
+0.000209 nats per attempt, match-weighted (95% paired interval
[+0.000166, +0.000255]). The difference is small but positive even
after omitting any one year (+0.000131 without 2026). The interval
conditions on the fitted models and does not capture dependence among
matches sharing players or uncertainty across future seasons.

| Year | Delivery loss B - A | Context error A | Context error B |
| --- | ---: | ---: | ---: |
| 2018 | +.000262 | +.04493 | +.02662 |
| 2019 | +.000111 | +.03255 | +.01439 |
| 2020 | -.000086 | +.04954 | +.01613 |
| 2021 | -.000007 | -.05859 | -.06958 |
| 2022 | +.000073 | +.03562 | +.01386 |
| 2023 | -.000004 | +.09946 | +.08015 |
| 2024 | +.000182 | +.11428 | +.07317 |
| 2025 | +.000475 | +.12070 | +.06624 |
| 2026 | +.000771 | +.12638 | +.06091 |

Context error is the mean signed residual of runs minus five per
bowler-credited wicket, not raw scoring error. In 2023-26 it fell from
0.11519 to 0.07012 per attempt, but this was not enough to improve
forecasts. The models share the same event classifier inputs except for
the ratings; neither separately models year-specific outcome rates.
This does not test individual changes of role or form, isolate batting
from bowling contributions, or invalidate the separate resource-level
result. Do not advance this variant to the opportunity or winner study.

From the repository root run `python -m unittest test_era_ratings` and
`python era_ratings.py` with the original IPL ZIP and pinned dependencies.
The output directory `era-ratings-results` (or `--out` with a fresh path)
contains match losses, metrics and a source/archive manifest.
