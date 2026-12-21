# Does the identity of the remaining XI help beyond the scoreboard?

IPL development diagnostic, not reopening the closed winner-model
selection ladder. Freeze before scoring. Forecast remaining first-innings
runs after overs 6 through 15, including final-ball wickets. Require a
regulation, complete, unadjusted first innings, no separate penalties,
valid observed rotation and known starting XIs. Stop on ambiguous prefixes.
Reconstruct unordered starters as in first-par. Apply substitutions only
through the checkpoint. Never read the next striker, incoming order,
future spells or actual total as predictors.

Annual 2018-26 test, earlier years only for fitting; player and ground
histories strictly before the fixture day. Fit separate standardized ridge
residuals (alpha 100) on top of rolling-par scaled Resource. No tuning.

- A: checkpoint, score rate, wickets and square, resource, par, venue,
  era, previous runs and dismissals, unknown replacement indicator.
- P: A plus pair progression (balls faced). B: P plus current pair
  historical batting rates. C: B plus waiting batting depth, expected
  entry order and remaining ability. D: C plus current bowling usage,
  remaining quota, historical role and ability. Keep a neutral prior
  for thin histories. Unknown replacement: integrate over unexposed
  active batters using historical slot counts plus one, removing the
  chosen player from waiting resources. Same projected bowling pool
  across both possible losses. No named Impact substitution guessed.

Primary C vs B MSE, require negative paired 95% upper endpoint and
negative change excluding 2026. Report A vs resource, P-A, B-P, D-C
and D-A, per checkpoint, and the subset following actual last-ball
dismissals. Equal checkpoint weights per fixture, then equal fixtures;
10,000 paired draws within year. Also report the IPL final after nine
overs and fixed-clock loss scenarios for each survivor. These are
model sensitivities, not validated causal player prices. No deployment.
