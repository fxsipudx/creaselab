# Does revealing the starting bowler improve the scoring representation?

Freeze before scoring. Diagnostic only; never use oracle inputs at issuance.
Keep the IPL [deployment-to-runs](deployment-runs.md) design, including
pre-day ratings, earlier-season deployment predictions from 2011, annual
ridge fits (alpha 100), remaining team runs and 2018-26 evaluation at
6/10/15. Compare A scoreboard, R role, C behavioral and O oracle.

1. Primary: all checkpoints with a next delivery. Reveal only its bowler
   to O. Spend that over and re-simulate the rest under C, same later
   random draws, unchanged cutoff pressure and player ratings. If outside
   the XI, rate this starter from prior history only and keep the original
   pool for the suffix. No knowledge of later substitutions or splits.
2. Secondary: require over 20 to have started, even if partial. On this
   restricted population refit **all** arms and compare O (all actual
   remaining over starters) and the next-only oracle. No shortened vectors,
   zero padding of unreached overs or future run, dismissal or delivery
   counts as features. One unit per starter even on a split over.

For each oracle require negative upper paired 95% endpoints vs A/R/C
in match-weighted MSE and negative differences excluding 2026. Average
within match first; 10,000 whole-match draws within year, seed 42.
Report equal-checkpoint and cutoff sensitivities. Compare full minus
next only within the same survivor panel. Require prior A/R/C RMSE
parity to 1e-9 on the original panel. Report selection and off-roster
counts. Future choices respond to events: not a causal effect, a bound
on all models, or a promotion test.

## Decision: neither oracle passed

Protocol `1eed965`. Forecasting the next starter more accurately is not
an established fix for remaining-run prediction. Even supplying every
future starter did not conclusively beat predicted deployment using these
phase averages. This does not imply that individual bowlers have no effect.

| Equal-match RMSE | Matches | Checkpoints | A | R | C | Next | Full |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Next reached | 592 | 1,773 | 20.772 | 20.742 | 20.747 | 20.756 | - |
| Over 20 reached | 573 | 1,717 | 19.821 | 19.701 | 19.724 | 19.729 | 19.631 |

Do not subtract across rows. Requiring the final over removed 19 matches
and 56 checkpoints; the smaller panel also uses its own training subset.
All 1,773 next overs were reached. One actual next starter and eight full
sequence assignments (including overlapping windows) were off the cutoff
roster. No extra availability information was supplied to the controls.

| MSE contrast within panel | Equal match [95%] | Without 2026 | Equal checkpoint [95%] |
| --- | ---: | ---: | ---: |
| Next - A | -.629 [-6.851,+5.686] | -1.990 | -.777 [-7.032,+5.537] |
| Next - R | +.606 [-2.584,+3.800] | +.500 | +.728 [-2.407,+3.912] |
| Next - C | +.370 [-1.500,+2.222] | +.509 | +.460 [-1.390,+2.312] |
| Full - A | -7.517 [-15.164,+.004] | -8.499 | -7.552 [-15.208,-.011] |
| Full - R | -2.782 [-9.378,+3.911] | -2.072 | -2.805 [-9.407,+3.884] |
| Full - C | -3.688 [-9.504,+2.155] | -3.262 | -3.697 [-9.529,+2.153] |
| Full - Next | -3.888 [-9.087,+1.106] | -3.640 | -3.897 [-9.106,+1.102] |

The full vs A upper endpoint sits almost exactly at zero and changes
sign with weighting. Neither comparison against R or C is close to
passing in the full panel. Intervals condition on the fitted models.

### Where identity helped relative to C

| Completed | Next - C MSE [95%] | Full - C MSE [95%], over 20 reached |
| --- | ---: | ---: |
| 6 | +1.956 [-1.533,+5.501] | -6.550 [-16.283,+3.205] |
| 10 | +.444 [-3.122,+4.064] | -1.551 [-10.616,+7.701] |
| 15 | -1.025 [-1.917,-.146] | -2.985 [-5.225,-.766] |

At 15 both improved on C but were worse than A: Next - A +7.293
[+3.443,+11.185], Full - A +5.597 [+1.826,+9.383]. These secondary
splits suggest assignment uncertainty alone does not explain the
late-innings issue. The feature block still averages away order, and
the shared regression pools checkpoints. No mechanism is identified.

Run `python deployment_oracle.py` after the deployment and deployment-runs
studies. The script checks saved C probabilities and A/R/C RMSE by
checkpoint and overall under both weightings. In `deployment-oracle.json`
RMSE order is A/R/C/Next[/Full]; contrasts subtract A/R/C[/Next].
