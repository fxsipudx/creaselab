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

## Decision: keep D experimental

Protocol `1f5c866`. The primary repeat-risk vacancy subset contains
2,132 exposures in 306 matches. D-A wicket log loss improved under
equal exposures, but not conclusively under equal matches. Run MSE
point changes also missed the guardrails. No rollout or live change.

| Wicket log loss, D-A | Equal matches [95%] | Equal exposures [95%] |
| --- | ---: | ---: |
| Repeat risk, vacancy | -.0001304 [-.0020072,+.0016119] | -.0006624 [-.0012983,-.0000154] |
| All vacancy attempts (4,762) | -.0005827 [-.0011125,-.0000601] | -.0007030 [-.0012175,-.0002027] |
| All repeat exposures (28,572) | -.0002438 [-.0005481,+.0000596] | -.0001887 [-.0004504,+.0000712] |
| All attempts (98,623) | -.0001420 [-.0002167,-.0000691] | -.0001537 [-.0002275,-.0000812] |

| D-A guardrail | Equal matches | Equal exposures |
| --- | ---: | ---: |
| All repeat seven-class loss | -.0018323 | -.0019157 |
| All repeat run MSE | +.0002985 | +.0000488 |
| All attempts seven-class loss | -.0004638 | -.0004728 |
| All attempts run MSE | +.0001207 | +.0001205 |

Both MSE intervals included zero under each weighting. Positive points
fail the rule; they do not establish that runs are less predictable.
Each bootstrap draw selects fixtures uniformly within year; exposure
estimates divide resampled sums by resampled counts. Short sequences
ending at the repeat dismissal can carry more weight per attempt under
equal-match scoring.

| Wicket loss increment | B-A | C-B | D-C |
| --- | ---: | ---: | ---: |
| Primary, matches | +.0008335 | -.0011525 | +.0001886 |
| Primary, exposures | -.0000694 | -.0005863 | -.0000067 |
| All attempts, matches | -.0000083 | -.0000244 | -.0001092 |

Most of the broad match-weighted point improvement appeared when
announced mid-over entrants were included. This is an observed-delivery
result and does not establish improvement from an earlier over cutoff.

| Wicket rate (%) | A | B | C | D | Actual |
| --- | ---: | ---: | ---: | ---: | ---: |
| Repeat vacancy | 5.776 | 5.703 | 5.661 | 5.655 | 4.597 |
| All vacancies | 6.145 | 6.083 | 6.064 | 6.063 | 5.502 |
| All repeat | 5.504 | 5.515 | 5.514 | 5.500 | 4.753 |
| All attempts | 5.612 | 5.592 | 5.592 | 5.591 | 5.486 |

### Why the observed rates differ

The 47,073 unique recent attempts had 5.479% wickets. Restricting
to the 23,300 distinct attempts in the repeat-risk panel gives 4.893%
(-.586 percentage points). Counting overlaps gives 28,572 exposures
at 4.753% (another -.140 points). These are changes in the observed
denominator, not components of the model's prediction error.

Separately, weighting the full recent rates in 64 cells (four clock
bands, two phases, first innings or three required-rate bands, two
striker roles) by repeat exposures gives 5.198%. All cells appeared
in both populations; no missing mass. This descriptive reweighting
accounts for .281 of the .726-point difference, leaving .445 points
within these coarse cells. It is not additive to the overlap breakdown.

### Reproduce

Run `python vacancy.py` after hazard calibration. `vacancy.json` stores
match and exposure scores in A-D order (wicket loss, class loss, run
MSE, predicted and observed wicket rates, predicted and observed runs).
Contrasts are D-A, B-A, C-B, D-C. Original baseline counts and all score
columns matched the prior report within 1e-9 under both weightings.
Archive participants proxy an announcement at the next delivery; there
are no independent real-time announcement timestamps. Intervals are
conditional on fits and reused seasons, not prospective confirmation.
