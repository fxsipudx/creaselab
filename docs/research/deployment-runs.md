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

## Result: no demonstrated transfer to remaining runs

Protocol `4f9dd15`. None of the four primary intervals excluded zero.
The behavioral model reduced RMSE by only .024 runs vs A and was .006
runs worse than R. The earlier success predicting starting bowlers does
not validate a run price for preserving one of them.

| Remaining-run RMSE | A | N | F | R | C |
| --- | ---: | ---: | ---: | ---: | ---: |
| Equal match | 20.772 | 20.852 | 20.857 | 20.742 | 20.747 |
| Equal checkpoint | 20.761 | 20.836 | 20.842 | 20.725 | 20.731 |
| After 6 | 25.439 | 25.435 | 25.445 | 25.285 | 25.293 |
| After 10 | 21.096 | 21.144 | 21.147 | 20.988 | 20.988 |
| After 15 | 14.145 | 14.409 | 14.414 | 14.421 | 14.436 |

| MSE change | Equal match [paired 95%] | Without 2026 | Equal checkpoint [95%] |
| --- | ---: | ---: | ---: |
| C-A | -.999 [-7.518,+5.731] | -2.498 | -1.237 [-7.734,+5.409] |
| C-N | -4.332 [-9.079,+.353] | -5.450 | -4.341 [-9.091,+.354] |
| C-F | -4.577 [-9.403,+.161] | -5.717 | -4.595 [-9.402,+.153] |
| C-R | +.236 [-2.217,+2.770] | -.009 | +.268 [-2.187,+2.800] |

The two half-path C-R refits gave +.210 and +.261 MSE. At ten overs,
where the behavioral choice model improved most over roles, C-R was
-.0014 MSE [-4.444,+4.415]. After 15, all four augmented models had
higher RMSE than A; C-A was +8.318 MSE [+4.184,+12.606]. Checkpoint
splits are descriptive, not independent selection tests.

The deployment forecasts assume a full innings and reconstructed
availability. Phase averages discard the ordering of individual spells
within each phase. A better forecast of who bowls an over need not change
those averages, and these results do not isolate why transfer failed.
Do not compare absolute scores to the earlier 6-15 reserve study: the
checkpoints, scoring training years and bowling pool differ.

### Reproduction

Run `python deployment_runs.py` after `python deployment.py`. All 1,773
evaluation rosters and behavioral probability matrices matched the saved
forecasts exactly. The 2018 scoring fit used 1,325 earlier checkpoints,
the 2026 fit 2,885. Local `deployment-runs.json` stores RMSE in A/N/F/R/C
order and contrasts C minus A/N/F/R, full paths then halves. Bootstrap
intervals condition on the fitted historical models and sampled paths.
