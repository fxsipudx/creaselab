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
