# Does a scoring environment persist across the bowling change?

Before scoring: repeat the [two-over](two-over.md) IPL panel and model E.
Test whether dependence across overs adds predictive value beyond extra
variation inside each over. No changes to batting, selection, support,
stopping or illegal caps. No claims about actual pitch or intent.

Use the existing seven-class scoring contrast (0,1,2,4,6,0,1)/6. At
every pre-attempt state let q be class probabilities after conditioning
on legal free-hit outcomes. Multiply class weights by
`1 + sign * a * (value - q @ value)`; preserve event splits. Fit a in
[0,1] on earlier years only with the existing equal-sign over mixture
likelihood, using dynamic pre-attempt probabilities and the same free-hit
conditioning. No retuning by season results. This preserves the equal-sign
mean at a fixed state, not necessarily the mean after evolving the state.

- E: no tilt, reproduce both innings and pooled previous scores to 1e-9.
- I: independent fair signs across overs.
- H: copy the first sign with probability 1/2, else use I's second sign.
- S: same sign throughout. Primary, not interchangeable with H.

Keep the 8,192 paired draws, two halves, year-stratified 10,000 paired
fixture bootstrap, weights and metrics of the previous study. Generate
signs independently of the original draws. Require negative paired upper
95% endpoints for S-I and S-E on CRPS, 25+ Brier and 2+ wicket log loss,
with negative changes in each half. Report I-E, H-I, first innings and
chases, 25+, 0-8 and multiple-wicket frequencies, and dropped mass.
Test synthetic dot/six variance and normalization before archive scoring.
Development only. No winner, tactical default or ledger changes.
