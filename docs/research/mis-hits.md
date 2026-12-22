# Do mis-hits show what the scorecard hides?

Two sides are 50 for 1. One has edged and missed more. Does it score fewer from
here? Written before scoring. One specification, no tuning.

**Data.** IPL 2018-24, full unadjusted matches. Control tags from the workbook
source (`control`), known for about 98% of balls. The second tag source
(`ctrl`, 2019-24) is a separate replication, never pooled.

**Mis-hit rate.** Tagged balls without a dismissal, up to the checkpoint in this
innings: `(not in control + 30 r) / (balls + 30)`, minus `r`. Here `r` is the
rate over earlier completed match days of the same season, starting from the
previous season's rate worth 2,000 balls, because taggers drift. Dismissals are
left out: the wicket count already has them.

**Primary.** First-innings runs still to come after 6, 10 and 15 overs.

- A: the live page's forecast (curve v3 table and recent scoring level), then
  least squares on that forecast, score relative to par and wickets, separately
  per checkpoint.
- B: A plus mis-hit rate times balls left.
- P: B using the mis-hit rate of the most similar of the last 100 innings at
  that checkpoint (score plus 6 runs a wicket).

Train on earlier seasons, score 2020-24. Equal weight per match, squared error,
10,000 whole-match resamples within year, seed 42.

**Pass:** B minus A and B minus P both have a 95% upper endpoint below zero.

**Secondary, cannot rescue a fail.**
1. Runs in the next 30 legal balls after 6 and 10 overs, both innings.
2. Winner loss at the six in-innings checkpoints, adding the mis-hit rate to v3.
3. The primary on the second tag source.
4. A planted effect: subtract 10 runs per 0.10 of mis-hit rate from the real
   outcome, scaled by balls left over 84. The test should find it.

## Result: fail. Mis-hits do not reveal it

335 matches, 2020-24. Squared error, runs; negative favours the mis-hit rate.

| Test | RMSE A, B, P | B minus A | B minus P |
| --- | --- | --- | --- |
| **Primary, workbook tags** | 21.51, 21.49, 21.64 | -0.81 [-5.43, +3.87] | -6.47 [-12.62, -0.29] |
| Next 30 balls, both innings | 11.25, 11.28, 11.28 | +0.59 [-0.13, +1.33] | -0.08 [-1.14, +0.98] |
| Second tag source | 21.32, 21.31, 21.34 | -0.36 [-6.08, +5.20] | -1.27 [-9.86, +7.38] |

Winner loss, added to v3: +.0006 [-.0011, +.0023].

The sign is also the reverse of the idea. After 10 and 15 overs, more mis-hits
went with slightly *more* runs later, probably because sides that swing harder
both mis-hit more and score more. That reading was made after the fact.

**How strong is this no?** The planted effect moved the fitted slopes by the
expected amount but, against the opposite real slope, was not detected as an
accuracy gain. The mis-hit rate varies little (sd .048). So the test rules out
a large benefit, not one worth a couple of runs.

**Decision:** no mis-hit feature, and no live commentary reader for it. With the
environment, player and tree studies, this ends the search for a scorecard-era
leap in the IPL win model until there is new data.
