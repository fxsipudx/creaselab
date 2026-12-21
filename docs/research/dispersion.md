# Fixed-mean first-innings dispersion

Development diagnostic, not a winner or location model. Before fitting,
measured the existing bridge's mean error decomposition and the spread of
the proposed variance input, not its predictive score. All years reused.

## Protocol before distribution scoring

- Reproduce every contribution observation and verify exact parity. B2
  first-innings phase/class conversions use prior six years only. For
  runs R and legality L per attempt use m=E[R]/E[L] and
  E[(R-mL)^2]/E[L] for variance through the next legal delivery in a
  fixed iid state. Preserve R-L dependence, including illegal wickets.
  Sum player-minus-neutral variance times legal opportunities across
  phases and roles. This is a feature, not an innings variance identity.
- Use 2018 to initialize; annual expanding fits for 2019-26 at each
  checkpoint separately, using earlier contribution records only.
  Forecast center is always the existing scaled scoreboard mean.
  Both regress squared residuals on standardized predictors with ridge
  alpha 1500 (innings study convention). A: par, score, wickets lost,
  expected runs and wickets remaining. B: same plus aggregate variance
  excess and summed wicket effect. No tuning, player run lift or refit
  on the scoring season. Floor fitted variance at one squared run.
- Take the same prior checkpoint residuals for each model, center and
  divide by population SD. Scale by predicted SD and add the scoreboard
  mean. Floor at zero then rescale to restore the exact mean. Use these
  equally weighted empirical atoms for CRPS and inverse-CDF intervals.
- Primary: B minus A in mean CRPS (runs), equal reached checkpoints
  within each match, equal matches. Require negative delta, upper paired
  95% percentile endpoint below zero (10,000 whole matches within years,
  seed 42), negative excluding 2026, and lower mean absolute coverage
  error across pooled central 50%, 80%, 90% intervals. Inclusive endpoints,
  match-weighted coverage. Report width, tails and individual checkpoints
  descriptively. No promotion from any single checkpoint.
