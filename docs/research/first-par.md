# Can first-innings context close the IPL expensive-over gap?

Before scoring: same IPL annual refits, historical eligibility, event
splits, dynamic kernel, six-illegal cap and three actors as dynamic-over.
Require control parity. Score supported first innings separately; chases
are a spillover check. Compare these fixed arms:

- A: dynamic control.
- E: A plus first-innings rolling 100 par, venue residual (prior match's
  total minus its then rolling par, 120 equivalent balls per innings,
  900 zero prior balls), and IPL 2023+ era indicator.
- S: E plus live first-innings surplus. Reference score is environment
  par times the fraction of expected runs used on the resource table
  frozen at the start of the match year. Update balls, runs and wickets
  on each path. No chase target, stop condition or future total in this
  feature. A resource benchmark, not a learned conditional score curve.
- T: S plus a first-innings-specific within-over runs coefficient.
- R: A with a non-neutral third actor only in first innings. Average
  unexposed XI component vectors with weights proportional to historical
  entries at the next batting position plus one. Keep zero balls faced.
  Reconstruct the starting XI as in cricket.fixture, never retain final
  order or future substitutes. Apply only completed prefix replacements.

Primary T vs A on first innings: require negative upper paired 95%
endpoints for CRPS and 15+ Brier plus a smaller absolute frequency gap.
Secondary adjacent contrasts E-A, S-E, T-S and isolated R-A; report
quiet overs, dismissals and actual neutral-actor exposure. Equal match
scores, 10,000 fixture draws within year; equal-over calibration. No
search or rule attribution, no change to live or winner models.

## Result: better aggregate calibration, no pass

Protocol `c119e66`. The dynamic control reproduced both previous IPL
scores to 1e-9 across 11,478 overs. First innings: 6,117 supported overs
in 579 fixtures. Lower is better. Changes are fixture-weighted.

| Contrast | CRPS change [95%] | 15+ Brier change [95%] |
| --- | ---: | ---: |
| T-A full | -.003315 [-.008371, +.001812] | -.000242 [-.000681, +.000197] |
| E-A environment | -.003713 [-.008384, +.000999] | -.000262 [-.000683, +.000160] |
| S-E surplus | +.000388 [-.001372, +.002237] | +.000017 [-.000168, +.000220] |
| T-S separate slope | +.000009 [-.000082, +.000100] | +.000003 [-.000001, +.000008] |
| R-A replacement | -.000037 [-.000360, +.000279] | +.000002 [-.000018, +.000022] |

| Equal-over frequency | A | E | S | T | R | Actual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 15+ | 13.50% | 14.62% | 14.62% | 14.62% | 13.52% | 15.14% |
| 0-4 | 19.06% | 18.39% | 18.33% | 18.31% | 19.06% | 17.69% |
| Dismissal | 28.85% | 29.03% | 29.01% | 29.06% | 28.85% | 29.10% |
| 20+ | 3.47% | 3.99% | 3.95% | 3.94% | 3.47% | 3.81% |

E removes 68% of the marginal 15+ gap. This does not establish better
individual probabilities. Neither primary score interval excludes zero.
For 5,361 chase overs, T-A **worsened** CRPS by .001236 [.000112, .002341]
and Brier by .000118 [.000029, .000210]. New inputs are zero on chases,
but refitting shared weights changes the chase predictions. Do not ship.

The third actor faced 3,237 attempts in 1,459 first-innings overs: 0.529
per supported over. These include illegal attempts and all batters outside
the original pair. R has no clear advantage. Zero component residuals
are a neutral prior, not evidence of low ability. R tests a one-over
weighted profile, not the value of protecting a particular wicket over
the rest of the innings.

## Interpretation and reproduction

The 2018 final at 70/2 after nine overs had rolling par 169.10 and
Wankhede adjustment +2.11. The resource benchmark at that point was
68.51, giving +1.49 surplus. With Chahar starting, T changed 15+ risk
from 6.59% to 6.71%; no payoff for saving another bowler is identified.

Resource tables use earlier years. The live benchmark is
`par_env * (1 - V[balls_left,wickets_lost] / V[120,0])`. In the kernel
the offset uses the path's legal ball and wicket count; its run component
is added to the score coefficient. Surplus and score therefore share
information. Their coefficients do not identify a behavioral mechanism.
The era flag has no training variation until the 2024 fit and is not an
estimate of the Impact Player rule's causal effect. Venue, era and rolling
par were tested together. The XI is reconstructed from scorecards, not
independently timestamped. Discard ordering and remove eventual entrants
before replaying prefix substitutions. Do not infer eligibility from the
eventual batting order.

Run `python first_par.py` after [dynamic-over](dynamic-over.md). Local
`first-par.json` uses A/E/S/T/R order for scores and calibration (actual
last), table order for changes and intervals, CRPS then Brier. Final
example risks follow 15+, 0-4, dismissal, 20+. A seventh historical
legal delivery is handled in the training lookup; forecasts still stop
at six. Maximum dropped path mass across arms beyond the six-illegal
cap was 1.28%; scores renormalize retained mass. Inspect that extreme
before relying on individual tail probabilities. Intervals do not
account for repeated retrospective research on this archive.
