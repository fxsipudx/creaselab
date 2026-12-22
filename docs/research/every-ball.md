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
