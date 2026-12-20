# Scoreboard v2: one development revision

Keep v1, the historical A/B comparison and its decision unchanged.
Before replay: at each legal-ball count fit one standardized logistic
regression with C=.025 on prior calendar years. First innings inputs:
score relative to rolling par scaled by fraction elapsed, wickets lost,
and expected runs remaining from the frozen annual resource table.
Chases: runs needed, wickets lost, expected runs remaining and first
score minus rolling par. Break: reuse the published single-feature
logistic (C=.05, prior standard decided matches only). Par is the mean
of the last 100 eligible first scores completed before match day, default
160. Refresh par, not fitted coefficients, within a year.

One run, no setting search. Check IPL 2018-26 match-weighted loss against
v1 on all seven checkpoints (including the same nominal rain proxies);
check first-six calibration slope against 1 and break log loss against
the published 520-game simple comparator. Adopt only if pooled loss is
no worse, first-six slope is closer to 1 and break loss matches or beats
the simple comparator to five decimals. Otherwise retain v1. These are
development checks, not a prospective pass. No B promotion or retuning.
