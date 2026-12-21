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
