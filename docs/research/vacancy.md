# Does training on vacant batting slots improve post-wicket forecasts?

Before scoring: compare uncalibrated annual seven-class delivery fits,
IPL 2018-26. Same original dynamic features, ridge, earlier-year labels
and prior-day profiles, allowed event law and evaluation sets as the
hazard study. Isolate representation before combining with any intercept.

* A original training: two known batters. Score vacancies with neutral slots.
* B add overs beginning with a vacancy after a last-ball wicket. Keep the
  survivor and neutral replacement. No actual incoming name in its features.
* C train on the expanded panel. Only for the missing opening slot use
  its announced entrant's prior profile when that batter actually strikes.
  Do not apply that profile to later replacement batters.
* D primary: match the information cutoff. At observed deliveries include
  the prior profile of any announced replacement on strike, including
  mid-over entrants. Keep the same over-start exposure covariate across
  arms. Before announcement use B, never the later observed profile.
  D vs C measures broader availability, not just vacancy inclusion.

All arms use identical actual-attempt evaluation labels. Include relief
bowlers at scoring; preserve starter-based training for comparability.
No hypothetical two-over re-scoring with observed identities. The hidden
branch is a separate fit (B), not a zero substituted into D after fitting.

Primary D-A on original repeat-risk vacancy exposures: negative upper
95% endpoint for wicket log loss under equal-match AND equal-exposure
weighting. Require nonpositive point changes on wicket and seven-class
loss and run MSE on full repeat risk and all attempts under both weights.
Report adjacent changes and broad vacancy calibration. Resample whole
fixtures within year (10,000, seed 42), recomputing exposure denominators.
Require original hazard report parity within 1e-9. No promotion.

Audit the rate difference from all unique recent attempts to repeated
window exposures: isolate restriction to unique exposed attempts then
overlap weighting. Partition recent attempts by legal age, phase, chase
pressure and role. Descriptively standardize recent rates to exposed mix
on common support only; disclose uncovered mass. These comparisons are
not behavioral or causal estimates. No future eligibility feature.
