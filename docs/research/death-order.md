# Does bowling order carry useful scoring information?

Before scoring. One first-innings forecast after 15 overs per eligible
IPL match (590 tests, 2018-26). Same prefixes, scaled resource residual
ridge (standardized alpha 100) and 2011-on nested choice fits as
[deployment-runs](deployment-runs.md), now fitting only this horizon.
Preserve early endings. Use the four historical performance rates of
[announced D](announced-bowler.md), not future updates or cross-league data.

- A scoreboard. B adds mean expected bowler rates over 16-20. C adds
  deviations of the five predicted slots from B. Hold C fixed and also
  average squared errors over all 120 permutations of expected slots
  (capacity control, NOT proposed legal rotations).
- D separate seven-class delivery simulation fitted to earlier IPL
  first-innings death overs. Use 4,096 sampled legal C-policy rotations
  and paired ball draws; propagate batter identities, faced counts,
  strike, score, wickets, replacements (neutral), all-outs and free hits.
  Compare to same simulation using each sampled rotation's mean rates.
  No later actual batting state or updated captain information.
- O diagnostic only on reached over 20: refit A/B/C and compare oracle
  mean and ordered actual starters, never their outcomes as features.
  Same selection for training and scoring. Not a causal upper bound.

Primary C-B remaining-run MSE must have negative paired 95% upper
endpoint, negative without 2026 and beat shuffled slots and A on point.
For connected advancement separately require negative upper endpoints
for D vs paired path mean and A, negative without 2026 and <1% rejected
paths per match. Report paired halves and CRPS for simulation. Bootstrap
10,000 whole matches within year, seed 42. No tactical action pricing.

## Separate limited-history transfer test

Keep the 604 announced starts with <60 IPL attempts. Use Cricsheet IDs
only, never names, for BBL/CPL/PSL/SMAT matches ended before IPL start
date. Use each league's pre-day phase residuals and pool with 100-attempt
shrinkage. No minimum outside experience: report no coverage and 240+
attempts. Fit on all earlier IPL starts. Compare frozen C role, D IPL
performance, D plus external experience (log attempts and phase share),
and that model plus four external performance rates. Primary last vs
experience and D, require both match MSE upper endpoints negative and
negative without 2026, same bootstrap. Shuffle held-out external rate
vectors among covered thin starts within season and phase as diagnostic.
No tuning, causal claims, or live changes.
