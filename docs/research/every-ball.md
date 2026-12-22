# Can one smooth model give a win chance after every ball?

Scoreboard v1 speaks at seven moments. The live screen needs a number after
every legal ball that moves sensibly. The research curve (v2) fits 239
separate regressions, so neighbouring balls can jump.

Written before scoring. One specification, one run, no tuning.

## Model: curve v3

Resource table: the existing annual table, plus the variance of runs still to
come from the same Markov chain. Scoring level: multiply the table mean by
`par / table[120, 0]`, where par is the mean of the last 100 eligible first
innings totals completed before match day (160 if none), as in v2.

- Chase: `z = (runs needed - 0.5 - expected runs left) / sd of runs left`.
- First innings: `z = (score + expected runs left - par) / sqrt(variance left
  + variance of a full innings)`.

Each innings has one standardized logistic regression (C = 1) on
`z, z*t, z*t^2, t, w, w*t`, where `t` is the share of the innings bowled and
`w` is wickets lost. `z` is clipped to [-6, 6]. The innings break is the chase
model at zero balls. Every legal ball of every earlier season trains it, and
each match has equal weight. The output is the side batting first's win chance.

Fits use earlier calendar years only. Par never uses the match day itself.
Settled states use the rules, not the model.

## Tests

Seasons 2018-26, IPL, BBL, PSL, CPL and SMAT, each fitted separately.

1. **Accuracy.** Match-weighted log loss at v1's seven checkpoints, paired
   with v1, 10,000 whole-match resamples within league and year, seed 42.
   v3 is acceptable for display if the pooled upper 95% endpoint of v3 minus
   v1 is below +0.005. It replaces v1 as the headline only if that endpoint
   is below zero.
2. **Simple baseline.** The same comparison against a required-rate model:
   logistic on required rate, wickets lost and balls left, fitted at the same
   checkpoints. v3 must beat it.
3. **Smoothness.** Mean absolute change per ball on dot balls and singles in
   chases, against v2, in points.
4. **Sense.** At every ball of a chase, an extra run must never hurt the
   batting side and an extra wicket must never help it, over a grid of
   ordinary states.

These seasons have been studied many times, so a pass allows use on the live
screen with its own public record. It is not proof of a better forecast.

## Result: good enough to show, not proven better

The first run exposed a bug. The runs table is lifted in rare states, the
spread was not, and the spread collapsed there (at worst a wicket "helped" the
batting side by 61 points). The specification asked for one chain, so the code
was corrected and the same test rerun. Both runs are given.

| Check, 2,403 decided matches | First run | Corrected |
| --- | --- | --- |
| v3 minus v1, pooled | -.0029 [-.0071, +.0013] | -.0034 [-.0076, +.0008] |
| v3 minus run-rate rule | -.0037 [-.0090, +.0015] | -.0042 [-.0094, +.0009] |
| v1 minus run-rate rule | -.0008 [-.0030, +.0014] | same |
| Move on a dot or single, IPL: v3, v2 | .490, .426 points | .494, .426 |

1. **Accuracy: passes for display**, does not replace v1. IPL alone was -.0063
   [-.0150, +.0023], mostly from 2026. PSL was worse, +.0121 [-.0024, +.0266].
2. **Simple baseline: fails.** v3 does not clearly beat run rate, wickets and
   balls left. Neither does v1 pooled, which had not been tested before.
3. **Smoothness: fails**, slightly rougher than v2.
4. **Sense:** a run never hurt. A wicket still helped by up to 0.2 points in
   lopsided states, so the shipped version takes the least favourable value
   among states with no more wickets down. 181,746 grid states then pass.

**Use:** the live page shows v3 because it covers every ball. v1 stays in its
own ledger. `ledger/live` records v1, v3 and the run-rate rule at the same
moments, so later matches can settle which is best.

**Known flaw, exploratory check.** The innings are fitted separately, and the
chance moves 5.1 points on average between the last ball of the first innings
and the break (90th percentile 12.0). Scoring the first innings through the
chase model cuts this to 1.8 with loss +.0012 [-.0008, +.0033]. Not adopted.

**v3.1, adopted 22 December 2026 for the live page.** From the tenth over of the
first innings, weight moves steadily from the first-innings fit to the chase
model asked about nine likely totals, reaching it fully at the end. The average
jump falls from 5.1 to 1.6 points and loss is unchanged: -.00003 [-.0004,
+.0004] against v3, on the same 2,403 matches. One blend was tried. Forecasts
logged before this carry no version field and are v3.

**v3.2, 22 December 2026.** Losing the last wicket could raise the batting side's chance
(BBL, 150 after 12 overs: 22.4% nine down, 28.8% all out). A side still batting is now never
rated below being all out for the same score. None of 121,040 first-innings balls since 2018
changes, so earlier results stand. `website/test/sense.js` checks it.
