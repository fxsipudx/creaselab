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

## Decision: retain state-only as the research comparator

Protocol `c38b048`. All 2,367 contribution records reproduced exactly
before adding variance. After the 2018 warm-up: 535 matches, 2,139
states, 2019-26. B minus A CRPS was -.000500 runs, paired 95% interval
[-.002611, +.001562]. B improved 259 matches and five of eight seasons.
Without 2026 the difference was +.000667. No advancement.

| Balls | A CRPS | B CRPS | B - A | Mean absolute SD change |
| --- | ---: | ---: | ---: | ---: |
| 0 | 18.59330 | 18.59630 | +.003009 | .133 |
| 36 | 14.44046 | 14.43563 | -.004822 | .265 |
| 60 | 11.85760 | 11.85673 | -.000874 | .139 |
| 90 | 7.73859 | 7.73931 | +.000715 | .056 |
| Pooled | 13.17594 | 13.17544 | -.000500 | |

| Nominal | A coverage | B coverage | A width | B width |
| --- | ---: | ---: | ---: | ---: |
| 50% | 49.86% | 49.91% | 30.183 | 30.180 |
| 80% | 80.09% | 79.91% | 59.697 | 59.693 |
| 90% | 89.83% | 89.88% | 75.566 | 75.560 |

Average absolute pooled coverage error fell from .135 to .104 percentage
points. This hides horizon differences: B's 90% coverage was 87.66% at
the start and 91.76% at ball 90. This is not the published chase curve.
The experiment changes scale only: neither shape nor skew is player-specific.
Regularization may suppress effects. Intervals do not account for shared
teams, fitted-model uncertainty or repeated use of these seasons.

## Pre-scoring diagnostics

Across the full 2018-26 panel the match-weighted baseline residual e
(actual minus forecast) averaged +.574831 runs and adjustment d averaged
+1.277702. The mean-offset term mean(d)*(mean(d)-2*mean(e)) was +.163596
of the +1.449067 MSE change; the centered term was +1.285470. The offset
alone does not explain the failed mean test. Wicket feedback was not tested.

At ball 60 baseline residual variance was 449.51 runs squared. The SD of
the summed player variance excess across observations was 12.06 runs
squared (5th and 95th percentiles -14.29, +23.88). A local square-root
approximation gives .284 runs of SD for a one-SD change in the input,
not a decomposition of actual uncertainty into pitch, players and collapse.

## Reproduction

With the [contribution study](contribution.md) inputs and its default
saved predictions present, run `python -m unittest test_dispersion` and
`python dispersion_study.py`. Specify `--out` for a fresh directory on
reruns. `dispersion-results` contains input hashes, forecast intervals,
scores and metrics. Before the first legal ball, pre-play inputs still
assume a reconstructed starting XI and the toss are known.
