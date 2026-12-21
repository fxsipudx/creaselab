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
