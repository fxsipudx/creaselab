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

## Decision: neither order test passed

Protocol `b473f46`. Retrospective development results only. Fitting
specifically at 15 changes the baseline relative to earlier mixed-horizon
studies. Negative MSE contrasts favor the first model.

| 590 matches | RMSE | MSE contrast [paired 95%] | Without 2026 |
| --- | ---: | ---: | ---: |
| A scoreboard | 13.8715 | - | - |
| B mean rates | 13.8785 | - | - |
| C ordered slots | 13.9696 | C-B +2.536 [-.267,+5.342] | +1.862 |
| Pooled shuffled C losses | 13.9669 | C-shuffle +.077 [-2.768,+2.913] | -.957 |
| Connected path mean | 13.7182 | - | - |
| D connected ordered | 13.7088 | D-mean -.256 [-.644,+.132] | -.543 |
| D vs scoreboard | - | D-A -4.486 [-11.597,+2.610] | -4.638 |

The small D-mean change remained negative in each half (-.225, -.288).
CRPS fell from 7.71907 to 7.71083, delta -.008239 [-.016621,-.000047].
This narrow secondary result cannot replace the failed MSE criterion.
The paired mean simulation removes both timing and within-path variation
in strength, not just ordering. It retains the same sampled legal rotation.
Only the C permutation control isolates timing at fixed slot values.

All 590 held-out slot distributions matched the original behavioral replay
exactly. The connected law uses pre-over wickets, score rate, over,
individual faced counts, phase batting rates and starter performance,
plus within-over legal balls, runs, falls and free-hit status. It uses
the existing historical IPL catch correction. Unknown initial strike
is mixed equally; incoming players have neutral ratings. Bowling plans
are drawn at 15, not adapted to subsequent scores. Both arms discard a
paired path if either overflows six illegal attempts in an over; at most
3/4,096 pairs per match. The comparison with A changes more than order.

### Oracle: conditional on reaching over 20

572 matches. A/B/C RMSE 13.4174/13.4231/13.5021; actual starter mean
13.4016, actual ordered 13.3666. Ordered minus mean MSE -.936
[-4.175,+2.179]; ordered actual minus predicted C -3.640 [-8.403,+.862].
Actual starters respond to future events. Neither these comparisons nor
the main study establish a causal value for moving a bowler to over 20.

## Limited IPL history: coverage but no adoption

109 of 172 players had outside evidence on at least one eligible date:
365/604 starts (60.4%) in the <60 IPL attempts group. SMAT supplied
229 starts (67 players), BBL 71 (22), CPL 58 (18), PSL 41 (13). Counts
overlap. 239 starts had no earlier bowling in these archives; 199 had
1-239 external attempts and 166 had 240+. Absence is not proof of no
experience. IDs are archive registry links, not independently verified
biographies. No fuzzy joins. External records are normalized against
their own competition's pre-day phase rates, not adjusted for opponents
or a measured league-strength conversion. Historical archive availability
is not independently timestamped.

| 220 matches, 604 overs | RMSE | Transfer minus control MSE [95%] |
| --- | ---: | ---: |
| IPL role only | 4.9911 | +.229 [-.058,+.532] |
| IPL performance | 5.0190 | -.051 [-.188,+.078] |
| Plus external experience | 5.0262 | -.123 [-.224,-.025] |
| Plus external performance | 5.0140 | - |

The last two contrasts excluding 2026 were -.019 and -.101. Against
IPL performance alone even the 240+ subgroup was inconclusive (+.051
[-.217,+.320]). Shuffling external performance among covered starts
retained some improvement vs experience (-.066 vs -.123 correctly
paired). This averages loss across donor assignments, not a permutation
p-value. Refit coefficients can change even uncovered predictions.
The results do not establish an incremental advantage over IPL-only
features. Do not promote a new prior or choose a cutoff on this sample.

### Reproduction

After `deployment.py` and `announced_bowler.py`, run `python death_order.py`
and `python league_prior.py`. Local `death-order.json` RMSE order is
A/B/C/shuffled loss then mean/D or oracle mean/ordered. `league-prior.json`
uses the table order then shuffled transfer; changes subtract each of
the first three controls from transfer. The IPL-only role and performance
RMSE checks reproduce the original limited-history scores within 1e-9.
