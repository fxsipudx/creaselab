# Does connecting two overs improve forecasts made before the first?

Locked IPL development protocol, before scoring. Not a prospective test.
The question is predictive: given the announced first starter, does carrying
simulated consequences into the next over improve the distribution of
total runs and wickets? This does not identify the best bowling policy.

## Clock and denominator

- Use the [dynamic-over](dynamic-over.md) regulation archive and prefix
  rules. Annual 2018-26 test folds; all fits, scalers, event splits and
  baselines use earlier completed years. Histories release only fixtures
  finished strictly before the local start date. Same-day games are embargoed.
  Report retrospective exclusions for interruptions/penalties separately
  from the point-in-time eligibility decision.
- Start after 6 through 18 completed overs, in either innings, with a
  valid prefix, two known survivors, active innings and a legal announced
  starter. In replay use the first delivery's bowler ID **only** as the
  announcement. Require 60 prior attempts for each original batter and
  starter 1 only. Do not read the recorded opening striker. Infer from
  prefix, mixing both orders equally when unknown.
- Label the next **12 legal balls or innings end**, including all illegal
  attempts and actual team runs through the stopping delivery. Count
  dismissals except retired hurt/not out. Count a winning boundary in
  full. Target reached and ten down absorb immediately, even on illegal
  balls. Never simulate a super over or pad with another innings.
  Flag miscounts, splits and archive exhaustion without an ordinary
  terminal condition; retain recorded outcomes, not a reached-over filter.
- Never select rows on the existence of over 2, starter 2's support,
  batting pair at the boundary, future substitution or final outcome.
  Use identical keys `(match, innings, completed overs)` across all arms.
  Retain uncensored first-over terminal mass once and only once.

## Fixed ladder

**A: direct state distribution.** Empirical joint histogram of the
observed two-over labels of the 200 nearest prior training windows in
the same innings type (all if fewer). Euclidean distance on training-
standardized completed overs, wickets down, run rate, prior-over runs
and dismissals, runs needed and required pace (last two zero in first
innings). Constant columns use unit scale; break ties by archived key.
Use all eligible training prefixes before the exposure threshold. Equal
neighbor weights. No player identities or simulated transitions. Clip
binary probabilities only for log scoring, not for the forecast.

**Shared B-E mechanics.** Reuse the dynamic control, not experimental
par/lineup offsets. Same first-over law given starter 1, same 7-class
event splits, neutral replacement profiles and finite illegal cap (six
per over). Advance time and phase, charge starter 1's quota and block
that starter from over 2 even if previously unseen. No future split is
assumed. Retain all non-exhausted previously used alternatives plus
the selector's OTHER category. OTHER keeps its probability and uses
the neutral 10-component bowling vector; do not renormalize onto named
bowlers. Apply historical shrinkage to thin named alternatives. The same
actual target, remaining wickets and early termination apply to every
arm, including B. Never condition on who actually started over 2.

**B: disconnected control.** Use the over-2 clock and deterministic
rotation update, but freeze the batting inputs, strike distribution,
scoreboard and previous-over signals at the original prefix for the
second forecast. Use original need with the new clock for predictive
features, **separate from actual branch need used for termination**.
Reset within-over counters. Draw over-2 batting inputs independently
from the original pair, without using first-over survival; these are proxy
profiles only, not permission for dismissed players to return. Freeze
the 24-feature selector at the original context with rotation advanced.

**C: connect scoreboard.** As B, but replace total score, wickets, need,
pace, pressure bucket, previous-over runs and falls with branch values
at the handoff. Keep B's batting proxies and fixed selector.

**D: connect batting.** As C, but pass surviving identities, correct
ends and balls faced (non-wides including no-balls) through the handoff.
Track distinct incoming slots even if both have neutral abilities.
Replace the dismissed end before applying running parity. After the
sixth legal ball reverse ends once more: ordinary odd running keeps
the last striker on strike; even running changes striker. Reset free hit
and legal/illegal counters. Retain the event kernel's documented limits
for exceptional crossings. A final-ball vacancy is fresh, not a peek at
the next recorded batter. Keep B's selector unchanged.

**E: connect captain response.** Primary challenger, fixed in advance.
Use D plus the [24-feature contextual choice](captain-context.md):
`over_data.snapshot`'s 17 columns plus the first seven role interactions
in `captain_context.context`, same `fit_choice` scaling and penalty.
No undated style/handedness column. Recompute the distribution for each
reached simulated boundary, including freshness, last-over falls, quiet
over, rebuilding, updated roles/capacity and matchups with surviving
known batters. Unknown replacements have zero direct history. Cached
live figures for eligible named bowlers are unchanged since starter 1
is blocked. A 17-feature fallback is not E.

## Reference before speed

Retain separate opening and within-over totals, pair/ends, exposures,
vacancy/freshness and selector context. At fixed prefix, entry score,
wickets, bucket and last-over totals follow from `(r1,w1)`, but faced
counts and replacement status generally do not. Once over 2 starts,
`r1+r2` and `w1+w2` alone do not recover the entry or local features.
Merge only states with identical future laws. Linearity permits batching
such transitions, not blindly seeding one cumulative-score tensor.

Before archive scoring, require a slow uncompressed path reference and
independent enumeration of tractable synthetic laws: dot/single, wicket
on ball six, no-ball then free hit, chase win and last wicket in over 1,
unknown strike, OTHER and exhausted quotas. Include equal first-over scores
with unequal faced splits, and equal cumulative scores with different
over-2 entry totals. Compare joint run/wicket mass and bowler marginals
to the reference (absolute tolerance 1e-10 for exact implementations).
Replay the 2018 final after nine and a late chase as real-state checks.
Report discrepancy, warm p50/p95 latency, hardware and capped mass before
adopting any optimization. No speed claim. If approximation is necessary,
freeze its error budget in a separate amendment **before** archive scores.
Never normalize within boundary branches: weight by reach and selection,
sum absorbed and continuing paths, audit retained plus omitted mass,
then normalize once. No branch dropping based on the observed future.

## Decision

Primary: E minus A **and** E minus B, on discrete run CRPS, Brier for
25+ runs and binary log loss for two or more wickets (natural logs,
clip to [1e-12, 1-1e-12]). Require all six paired upper 95% percentile
endpoints below zero. No picking D instead after seeing scores. Average
overlapping windows within fixture, then weight fixtures equally. Draw
10,000 paired whole-fixture bootstrap replicates stratified by year,
seed 42. Report matched denominators, point changes and both endpoints.

Secondary: C-B, D-C, E-D on the same scores. E-D need not improve run
CRPS. Report over-2 starter category log loss only on reached decisions:
score the **pre-over-1 predictive mixture conditional on reaching over 2**,
not the selector supplied with the actual first-over result. Separately
label an observed-boundary diagnostic if used. Report OTHER shares,
run RMSE, 0-8 and any-wicket Brier, and equal-window forecast vs observed
25+ rates by innings for every arm. Show 2018 final as illustration only.
No implied causal decision value, no modification to live forecasts.

## Pre-score denominator audit

Protocol `2b85dec`. Run `python two_over_panel.py`. No A-E fits or scores.
The 11,000 unique windows span 592 fixtures. Second-starter diagnostics
are labels only; thin and OTHER can overlap.

| Windows | First | Chase | Total |
| --- | ---: | ---: | ---: |
| Eligible | 5,798 | 5,202 | 11,000 |
| Reached second decision | 5,796 | 5,066 | 10,862 |
| Ended before second decision | 2 | 136 | 138 |
| Second starter below 60 | 408 | 464 | 872 |
| Second starter not previously used (OTHER) | 719 | 730 | 1,449 |
| Unknown opening strike | 62 | 74 | 136 |
| Split bowling within window | 6 | 17 | 23 |

The 138 early endings were 132 completed chases and six all-outs.
No eligible label exhausted the archive prematurely. Seven method matches
and eight format/incomplete matches were excluded; no penalty innings.
One invalid prefix stopped later starts. At the decision level 685
starts were ineligible before support and 3,287 lacked initial support.
The panel audit tests the forecast clock and labels, not kernel equivalence.

## Pre-score numerical amendment

Use paired independent uniform paths (8,192 per window, two 4,096 halves,
seed derived from window key) rather than merging incompatible histories.
Same first path and second random numbers across B-E. Sample class and
within-class event by one inverse CDF. Average the selector probabilities
before drawing a candidate. Report rejected paths per arm. No resampling
within branches. Score the finite empirical forecasts as issued; report
half-panel paired changes. No advancement if either half reverses a primary
improvement. Report zero-frequency and clipping limitations.

Before scoring: exhaustive unmerged binary paths on small laws, including
strike and exposure, versus an independent calculation (1e-10). For the
2018 final after nine and first supported 2018 chase after 18 overs,
compare two independent 131,072-path runs: maximum difference <= .01
on run CDFs, 25+, multi-wicket and reached selector marginals. Check
first-over marginal against the deterministic kernel to .01 CDF.
These are engineering tolerances, not bounds on individual 8,192-path
forecasts. No approximation of state by aggregating path histories.

## Result: three of six checks passed, no advancement

Plan `2b85dec`, numerical amendment `a984860`. All 11,000 windows
scored in 592 fixtures. Lower is better throughout. Scores below average
within match before averaging across matches; RMSE is the square root
of that mean squared error.

| Model | CRPS | 25+ Brier | 2+ wickets log loss | RMSE | 0-8 Brier | Any wicket Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A direct | 3.763406 | .131694 | .366698 | 6.761 | .071977 | .240416 |
| B disconnected | 3.625668 | .127381 | .366337 | 6.575 | .067919 | .238919 |
| C scoreboard | 3.623389 | .127173 | .365902 | 6.573 | .067876 | .238880 |
| D batting | 3.619450 | .127036 | .366057 | 6.567 | .067899 | .238844 |
| E captain | 3.619440 | .127037 | .366034 | 6.567 | .067905 | .238845 |

| Change | CRPS [paired 95%] | 25+ Brier [paired 95%] | 2+ wickets log loss [paired 95%] |
| --- | ---: | ---: | ---: |
| E-A | -.143966 [-.173595,-.114492] | -.004657 [-.006264,-.003111] | -.000664 [-.003586,+.002331] |
| E-B | -.006227 [-.012390,-.0000792] | -.000344 [-.000699,+.0000163] | -.000302 [-.000999,+.000390] |
| C-B | -.002279 [-.006522,+.002038] | -.000208 [-.000460,+.000047] | -.000435 [-.001045,+.000182] |
| D-C | -.003938 [-.007203,-.000662] | -.000137 [-.000324,+.000053] | +.000156 [-.000093,+.000411] |
| E-D | -.000010 [-.000116,+.000096] | +.000001 [-.000006,+.000008] | -.000023 [-.000053,+.000005] |

All six primary point changes were negative in both independent halves.
E-B CRPS changes were -.006555 and -.005869. The D-C improvement in
CRPS was the clearest incremental contribution, not proof of a causal
strike effect. E-D CRPS changed sign across halves. On the 10,862
reached second decisions, pre-window starter log loss improved from
1.245972 to 1.244056 nats (change -.001916, interval [-.002570,-.001280]).
Match-weighted OTHER forecasts were 14.51% frozen and 14.47% contextual
vs 13.67% observed (different weighting from the window counts).

### Tail check

| Equal-window 25+ frequency | A | B | C | D | E | Observed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First innings | 16.66% | 17.92% | 18.34% | 18.19% | 18.19% | 20.35% |
| Chase | 12.22% | 15.84% | 15.01% | 14.95% | 14.95% | 15.61% |
| All | 14.56% | 16.93% | 16.76% | 16.66% | 16.66% | 18.11% |

Connecting the overs did not remove the first-innings miss. In chases
B's marginal frequency was closer. E-B first-innings multiple-wicket
log loss worsened by .000843 [.000124,.001591], a secondary warning.
Do not infer a pitch effect from frequency discrepancies alone.

### 2018 final: conditional scenarios, not a ranking

SRH 70/2 after nine. E integrates over second-bowler choices and does
not receive Jadeja's actual selection. Only Chahar's window is scored.

| First starter | Mean runs | 25+ | 0-8 | Any wicket | 2+ wickets |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chahar | 15.66 | 7.40% | 8.92% | 35.30% | 6.15% |
| Ngidi | 14.23 | 3.86% | 13.11% | 35.67% | 6.45% |
| Thakur | 14.90 | 5.40% | 11.58% | 35.99% | 6.49% |
| Karn Sharma | 14.85 | 5.21% | 10.89% | 36.15% | 6.24% |
| Bravo | 15.30 | 6.05% | 9.40% | 35.72% | 6.46% |

Chahar conceded three, Jadeja 17, neither took a wicket. Neither the
realized 20 nor the alternative forecasts identify the optimal first
bowler or the value of saving overs for later.

### Numerical audit and reproduction

Run `python -m unittest test_two_over_panel test_two_over`, then
`python two_over.py` with the local IPL archive. The unmerged binary
reference enumerates all 4,096 dot/single sequences and compares to
product quadrature through the compiled engine. A separate wicket
reference checks the joint distribution and selection marginals.
Real fixtures use sampled paths, **not** exact convolution. For the
2018 final and late chase `1136562` the maximum independent-run
discrepancies were .001999 and .002251. Both first-over CDF checks
passed the .01 tolerance. On an Apple M2 with four concurrent workers,
warm draw plus propagation for all B-E arms took 24.44 ms median,
32.46 ms p95, excluding model fitting, feature construction and scoring.
Maximum rejected path fraction was .4395% per arm; mean E rejection
was .00108%. Rare events can receive zero simulated frequency; clipping
limits, but does not eliminate, the resulting log-score sensitivity.
The bootstrap conditions on fitted models and sampled forecasts.

Local `two-over.json` uses A-E rows, with MSE rather than RMSE in
the fourth column. Change arrays are full, first half, second half in
the contrast order above. Calibration appends observed frequency;
selection lists frozen/connected losses, frozen/connected OTHER shares
and observed share. Final arrays are 25+, 0-8, any wicket, 2+, mean.
These repeatedly examined seasons are development data only.
