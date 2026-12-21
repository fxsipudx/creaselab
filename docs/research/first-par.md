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
