# Does better bowling deployment prediction improve remaining-run forecasts?

Before scoring: match the IPL [deployment](deployment.md) checkpoints
after 6/10/15 first-innings overs (592/591/590, 2018-26). Target actual
remaining team runs, including early endings. No chase or action labels.

Generate deployment probabilities from 2011 onward, fitting both choice
models only on earlier seasons even for scoring-model training rows.
Player histories update on earlier completed dates. Require all held-out
behavioral probabilities and roster order to match the prior replay.
For each 2018-26 season train five standardized ridge regressions
(alpha 100) on the same 2011-to-prior-season checkpoints. Predict residuals
above scaled Resource, floor total forecasts at zero. No tuning.

- A: remaining-depth scoreboard/environment only.
- N/F: add nominal/legal ticket shares on the same active XI as R/C,
  using exact phase expectations, not the earlier reserve proxy pool.
- R/C: add role-only/behavioral phase expectations from the frozen
  4,096-path rotation forecasts. Use only the cutoff, never actual future
  assignments, substitutions, innings length or later score progression.

The four augmented arms use identical [reserve](feasible-reserve.md)
features: phase averages of shrunk run and wicket residuals, reliability
and previously used share. Zero for no remaining middle overs.

Primary: C minus each of A/N/F/R in remaining-run MSE. Require negative
upper paired 95% endpoints and negative points excluding 2026 for all
four. Weight checkpoints equally within match, then matches equally;
10,000 year-stratified match resamples, seed 42. Report equal-checkpoint
and cutoff sensitivities and refit R/C on each path half. No claim of
causal value or promotion. If unsupported, do not price bowling actions
from these features.
