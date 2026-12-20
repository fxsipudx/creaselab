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

## Decision: retain v1

Specification `c7f0eb5`, frozen implementation `8c195f0`. On 601 IPL
matches, v1 loss .543724 vs v2 .545001; paired v2 minus v1 +.001277,
95% interval [-.005869, +.008325]. This misses the development guardrail,
not proof of harm. The first-six slope improved from .757 to .901.
On the original 520 eligible breaks, .583702 fell to .576525 by
construction: all probabilities match the published comparator after
orienting the team names. These are not independent evidence.

Run `python scoreboard_v2.py` with the local IPL archive and published
winner CSV. Requires a fresh `scoreboard-v2-results` directory. The
manual ledger still uses v1 at its seven checkpoints. The pre-match BBL
record for fixture 1545505 is a coin control only; it is not a v2 test.

## Research curve

`python score_curve.py --league ipl --match 1535465` prints JSON lines
for each active legal-ball state plus the break. `first_win` always
refers to the side batting first. No post-result forecasts. Historical
curve demos (not the paired panel) require a standard unrevised target.
For a single manual state use `python score_curve.py --snapshot state.json`
with local JSON such as:

```json
{"date":"2026-05-31","innings":2,"legal":60,"score":86,"wickets":3,
 "target":181,"limit":120,"adjusted":false}
```

Supply the fixture date, not the next day. Use innings 1 with null
target or innings 2 with legal=0 and zero score/wickets for the break.
`through` includes earlier same-year scores for par; model fits and
neighbor samples stop at the previous year. Historical availability of
an archive at issue time is not established by a replay.

`remaining` describes additional runs actually scored before the innings
ends. Use up to 100 prior standard decided neighbors at the same legal
ball count by score, wickets and (in chases) runs required. Map successful
chases to the current requirement plus their historical overshoot; cap
unsuccessful ones below the target. These are separate estimates, not a
joint simulation with winner probabilities. Independently fitted points
can jump between balls.

On standard decided 2026 IPL games the empirical 5th-95th percentile
range covered 61/71, 59/71 and 62/71 first-innings outcomes at 6, 10
and 15 overs, then 55/71 at break and 62/71, 61/70 and 58/66 in chases.
Undercoverage, particularly at the break, rules out calling these
calibrated intervals. No rain or revised-target support.
