# Innings forecasts, player transfer and resources

[Research index](../../RESEARCH.md) | [Reproduction guide](../../REPRODUCE.md)

## Direct innings forecasting

**Decision: do not replace the post-toss winner models.** A direct forecast
of first-innings runs avoided delivery simulation but barely improved score
error. The bigger improvement came from waiting until the target was known,
not from adding lineup features to the chase model.

```sh
python innings_study.py --fixture example.json
python innings_study.py --out innings-replay
python -m unittest
```

Supply a post-toss fixture with the two starting XIs. `first` names the
batting side. `normal` and `quantile` are **first listed team** winner
probabilities, before the first ball. `chase_curve` is instead the
**second batting team** win probability at hypothetical targets. For a
target T, use logistic(logit_at_par + slope * (T - 1 - par)). `q10grid`
contains first-innings score quantiles from 5% to 95% at ten-point steps.
`w1_probs` and `w2_probs` are distributions over wickets lost from 0 to
10, based on the 100 nearest historical fixtures. They are diagnostics,
not inputs to the win model. A successful chase ends early, so no
unobserved full-length second-innings total is treated as a label.

### Matched winner forecasts

| Log loss, lower is better | 2018-25 (528) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Frozen post-toss trees (`transfer`) | .69527 | .68715 |
| Frozen adjusted player regression | .69525 | .68068 |
| Chase simulator | .70541 | .68819 |
| Gaussian score integration | .70989 | .68189 |
| Quantile score integration | .70831 | .67989 |

Relative to trees, development loss increased by .01462 for Gaussian
(paired season bootstrap 95% interval +.00158 to +.02951) and .01304 for
quantiles (-.00063 to +.02797). Do not select based on 2026 alone.

Player ratings and venue history update only after completion day. Refit
on prior seasons only. Score models predict deviations from the last 100
eligible first innings. The Gaussian model fits ridge regression for the
mean and squared errors from earlier-season forecasts for the variance.
The other fits ten boosted quantiles and sorts them to prevent crossing.
Integrate logistic chase probabilities over these scores using 41-point
Gaussian quadrature or ten equal-weight quantiles, respectively. Other
inputs include toss, scoring era, venue, Elo difference and phase-specific
batting and bowling strengths. Neither the realized target nor the
shortening indicator enters the pre-match forecast.

### Score and innings-break checks

Only decided matches with 20-over chase targets and no method adjustment
train the models or enter score diagnostics. All decided matches remain in
the primary winner evaluation. On the 520 eligible 2018-25 matches,
first-score MAE was 25.04 runs for Gaussian, 25.20 for the quantile median,
25.07 for rolling par and 25.07 for simulation. Nominal 90% intervals
covered 88.65% and 86.35% for Gaussian and quantile, respectively.

| Innings break only, log loss | 2018-25 (520) | 2026 (71) |
| --- | ---: | ---: |
| Actual first score minus rolling par | .57653 | .57452 |
| Same score plus full context | .58932 | .57329 |

On the earlier seasons, extra features increased loss by .01280 (95%
interval +.00125 to +.02419). The score-only model called 362/520 winners.
This is not pre-match accuracy. `target_check.py` fits the single-feature
control independently and reads saved chase coefficients for comparison.
For fresh replication run `python innings_study.py` followed by
`python target_check.py` in a copy without `innings-results/`. Both retain
existing outputs rather than overwriting them. In `target-check.json`,
`transfer` means the single-feature innings-break control.

## Do player effects travel between teams?

**No promotion.** Adding shared player identities to a franchise model
did not reliably improve pre-ball forecasts. This tests how much can be
learned from win/loss labels, not whether individual players matter.

Unlike [interaction-based T20 ratings](https://arxiv.org/abs/2209.06346),
this model fits the winner directly. Each match contributes one observation
with opposing signs for the two starting XIs. A regularized logistic model
jointly estimates league-specific team, toss and batting-order effects
and one shared coefficient per player. With L2 penalty C=1, feature scales
are .18 for teams, .10 for toss and batting first, .06 for players; these
are assumptions, not estimated variances. Match weight halves every 730
days. Refit on matches completed strictly before the forecast date.
Historical starting XIs are still scorecard proxies.

| Post-toss log loss | 2018-25 (528) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Franchise, toss and batting order only | .69400 | .68837 |
| IPL-only player model (`domestic`) | .69557 | .68778 |
| Six competitions, shared players (`linked`) | .69534 | .69110 |
| Shuffled cross-league IDs | .69589 | .68778 |
| Existing post-toss trees | .69527 | .68715 |

The stated gate required lower paired loss than domestic, shuffled,
trees and coin with season-bootstrap intervals excluding zero. Linked
minus domestic was -.00023 [-.00116, +.00067]; linked minus shuffled
was -.00054 [-.00176, +.00052]. Linked lost to the franchise-only model
by .00135 [+.00015, +.00258]. A single fixed permutation (seed 42)
per fixture shuffles external IDs shared with past IPL or current starters,
including debutants. It preserves external teammate relationships; this
is a placebo, not a permutation significance test.

In 197 development fixtures at least one starter's last decided IPL
appearance was for a different franchise. Linked scored .69677 there,
versus .69668 domestic and .69640 shuffled. On average 21.47/22 starters
had previous external appearances. Twenty external decided matches
failed lineup checks (14 SMA, 6 internationals); none failed in the IPL.

### Synthetic recovery check

Separate diagnostic, not real scores: replace all outcomes on the real
schedule with draws from fixed independent normal player and league-team
effects (logit SD .06 and .18). Across 12 seeds with annual rather than
daily refitting and actual XIs at forecast time, linked beat domestic in
only 6 runs (mean difference -.00004). Knowing the generating probabilities
beat franchise-only by .01339 on average; linked recovered just .00064
against that control. The oracle also knows exact team effects. This small
simulation is not a power estimate, but shows why a negative result cannot
rule out real player effects. One match result provides little information
about which of 22 players contributed.

## Does the cost of a wicket improve player ratings?

**Decision: useful for remaining runs, not promoted for match winners.**
Following the first-innings approach in [Resource Estimation in T20
Cricket](https://www.sfu.ca/~tswartz/papers/perera.pdf), estimate remaining
runs, not a second-innings total censored by a successful chase. This is
a transition model, not a reproduction of that paper or an official DLS table.

Before each season, use earlier completed IPL first innings only. In each
over and wicket state, shrink mean runs and the joint frequencies of legal
deliveries and dismissals toward the same over's pooled rates (150 prior
deliveries). Solve backwards for expected remaining runs V(b,w), with
b legal balls left and w wickets lost. Account for illegal deliveries that
leave the state unchanged. Require nonnegative marginal values for extra
balls and wickets in hand. Zero balls or ten wickets ends the innings.

Delivery value is runs plus the change in V. These values sum to final
runs minus initial V. To isolate the original five-run assumption, only
change the penalty for bowler-credited wickets in player ratings:
V(b',w) - V(b',w+1), where b' is balls left after that delivery. This
is not the causal effect of removing a specific batter. Run outs change
the state but do not give bowlers wicket credit. A second control uses
the same season's table averaged over prior delivery states. Chases,
nonstandard innings and 2008-09 warmup retain five. Prices only update
subsequent ratings after completion, never the current forecast.

1,200 first innings qualified through 2026, including two matches without
a winner. Require a 20-over chase target, no adjusted method and a first
innings ending on 120 legal balls or ten wickets. Three nominally full
records failed the last check (335987, 419155, 501202).

### Remaining runs

Forecast from the first delivery state at each checkpoint. Compare a
training mean, a five-run penalty per wicket and the learned curve. The
latter two are centered to the same prior mean at each checkpoint. Count
only innings reaching the checkpoint. Errors are RMSE in runs.

| 2018-25 | n | Mean | Five | Learned | Learned minus five, 95% interval |
| --- | ---: | ---: | ---: | ---: | --- |
| 6 overs | 521 | 28.46 | 27.22 | 27.04 | -0.45 to +0.09 |
| 10 overs | 521 | 23.96 | 22.28 | 22.12 | -0.31 to -0.02 |
| 15 overs | 520 | 15.82 | 14.67 | 14.28 | -0.52 to -0.26 |

Paired bootstrap over eight seasons, 5,000 draws, seed 42. Checkpoints
are correlated and intervals are not adjusted for multiple comparisons.
The 15-over comparison favored learned values in all eight seasons.
Exploratory 2026 (71 innings): 14.64 vs 14.91 at 15 overs.

### Post-toss winner log loss

| Model | 2018-25 (528) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Existing player regression, five | .69525 | .68068 |
| Learned annual constant | .69540 | .68055 |
| State-dependent penalty | .69452 | .68123 |

Learned minus five: -.00073 (paired season 95% interval -.00162 to
+.00020). Learned minus annual constant: -.00088 [-.00208, +.00044].
Neither comparison establishes a winner improvement. All 601 control
probabilities reproduce the earlier adjusted model within 1e-10.

### Synthetic skill recovery

For each of 20 seeds, simulate 600 innings with known run and wicket
probabilities. Give 100 synthetic batters different boundary and dismissal
rates and the same 400 sampled states. Compare centered average values to
the analytical expected skill differences. Mean RMSE in runs per ball:
fixed .09261, annual constant .07506, dynamic .07631, exact state prices
.08049. Even true marginal costs introduce sampling noise when averaged
over rare dismissals. This checks the valuation component, not the whole
player or winner pipeline. It does not establish a dynamic advantage
over a learned constant. No win-probability-added claim follows.
