# Final historical IPL player bridge: future wicket costs

Single development diagnostic. The direct sum and dispersion results,
input correlations and resource prices are already known. Stop historical
IPL player-model selection after this comparison regardless of outcome.
No winner test, ledger change, recentering, coefficient fit or tuning.

## Protocol before scoring

Reproduce the contribution study's 592 matches and 2,367 observations
exactly. Preserve checkpoint information and exposures; retain the
batting plus bowling changes in expected runs and wickets for each
remaining phase. Divide by scheduled remaining legal balls of that phase
to get dr and dh. Freeze these increments at forecast time.

Start with the annual Resource transition probabilities p[legal,out]
and scaled value V. Recurse on the **difference** from V. This holds
the baseline's monotonicity adjustment fixed, including on sparse cells.
For q = p10 + p11, transfer q*dh from p10 to p11, bounded by available
mass. Keep illegal transitions fixed. Add q*dr runs per attempt.
If the transfer is t, b balls remain and w wickets are down:

    D[b,w] = (q*dr - t*(V[b-1,w]-V[b-1,w+1])
              + (p10-t)*D[b-1,w] + (p11+t)*D[b-1,w+1]
              + p01*D[b,w+1]) / (1-p00)

Zero differences after all-out or exhaustion. Forecast max(0,V+D).
This prices only future deliveries. It is not an estimate of causal
wicket costs. The matched control keeps dr and all-out stopping but
sets dh to zero. Raw direct sum remains a descriptive reference.

Primary: feedback minus scaled scoreboard remaining-run MSE, equal
reached checkpoints per match then equal matches. Require negative mean,
negative upper paired 95% percentile endpoint (10,000 match draws
within year, seed 42), negative without 2026, and lower MSE than the
matched control. Report feedback minus control with the same resamples,
per-checkpoint scores and adjustment SD descriptively. Keep the original
wicket forecast unchanged. A pass would warrant prospective testing only.

## Decision: stop retrospective IPL player-model selection

Protocol `9ee27e3`. No pass. The 2,367 direct records reproduced exactly;
no hazard transfer required clipping. Feedback minus scoreboard MSE was
+2.146 runs squared (paired 95% interval -9.375 to +13.686), +3.097
without 2026. Feedback minus matched control: +.904 (-2.025 to +3.801),
+.141 without 2026. Neither comparison establishes harm or benefit.

| RMSE in runs | Scaled scoreboard | Run-only recursion | Feedback |
| --- | ---: | ---: | ---: |
| All | 24.3623 | 24.3878 | 24.4063 |
| Pre-play | 32.8189 | 32.7988 | 32.8639 |
| 36 | 25.5035 | 25.6265 | 25.6166 |
| 60 | 21.2093 | 21.2260 | 21.2276 |
| 90 | 13.7675 | 13.7161 | 13.7125 |

Feedback reduced adjustment SD from 3.493 to 3.149 runs. For adjustment
d and scoreboard residual e, mean d squared fell from 13.810 to 11.791
but twice mean d*e fell further, from 12.568 to 9.645. Shrinking the
spread did not improve alignment with future scores. The observed-state
resource table does not distinguish pitch selection from causal wicket
costs. Only the baseline state evolves, not the phase-level player inputs.
Resampling does not account for shared teams, repeated analysis or fitting
uncertainty. No winner or official ledger model was changed.

An independent forward state-mass calculation matched both recursions
within 4e-13 runs. Reproduce with `python -m unittest test_wicket_feedback`
and `python wicket_feedback.py` after the [contribution study](contribution.md)
and its prerequisites. Use `--out` for a fresh output path. In
`feedback-results/metrics.json` paired arrays are feedback minus scoreboard,
then feedback minus control. Phase rows contain total run and wicket effects.
