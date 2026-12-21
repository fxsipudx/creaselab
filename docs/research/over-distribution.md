# Can pressure improve an over distribution?

Development protocol before scoring. Use the supported phase-strike panel
and its annual, strictly prior-year fits. IPL primary; replicate unchanged
in BBL, CPL, PSL and SMAT. Reuse fixed B2 pre-day component vectors. Compare
two seven-class multinomial logits (standardized C=.01): over, innings,
wickets, score rate, batter experience and components, versus the same
plus required pace, runs needed, state-response cells, recent over totals
and wicket interactions. Freeze covariates at over entry per actor, with
zero exposure and neutral ability for incoming batters. Model the starter
through the over. Score delivery log loss with the recorded pre-attempt
striker; never use future strike for the over forecast.

Illegal takes priority over dismissal, then off-bat four/six, then legal
team 0, 1, other running. Split classes into events by training frequencies,
retaining actual run amounts, wicket end and extra type. Approximate end
changes by running parity. Condition free hits on permitted dismissals.
Sum paths through six legal balls, victory or all out; report omitted
mass beyond six illegal attempts, not a simulation. Mix uncertain initial
strike equally. Primary output is joint team runs and wickets, with
individual first moments and dismissal marginals, not a four-way joint.

Require lower team CRPS and seven-class log loss with paired 95% upper
endpoints below zero (10,000 fixture draws within league-year, equal
matches). Report per-over calibration, Brier and binary log loss for
15+, <=4 and any dismissal. Check under-pace risk on chases. Report
whole-over scoring latency separately from fitting. No tuning, live
promotion, causal claims or claim of exact cricket mechanics.

## Boundary audit

IPL 2018-26, regulation chases, 0-3 wickets down entering over 16.
Wide/no-ball counts are attempts, not runs. Retired hurt is not a wicket.

| Required rate | n | Runs | Fours | Sixes | Illegal | Any boundary | Multiple | 15+ | Any dismissal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| <8 | 122 | 8.96 | .72 | .40 | .23 | 88 | 36 | 11 | 31 |
| 8 to <12 | 83 | 9.93 | .66 | .51 | .27 | 58 | 27 | 14 | 24 |
| >=12 | 42 | 11.43 | .64 | .76 | .36 | 30 | 18 | 9 | 24 |

Any boundary: 72.1% to 71.4%, yet multiple boundaries rise from 29.5%
to 42.9%. Sixes alone account arithmetically for 2.16 of the 2.47
additional runs per over. This is not evidence about field placement,
delivery length, intent or bimodality. In the last band 13 overs had
both a dismissal and a boundary, 11 dismissal only, 17 boundary only and
one neither. The [supported sample](state-response.md) had 96/71/32
fixtures, not 122/83/42. Its high band had 16 dismissals in 32 overs
(counting overs with at least one), eight also with a boundary.

## Decision: IPL research pass only

Plan `f90810c`. Same 28,520 overs, 1,736 matches. Change is pressure
minus control. Lower is better. Delivery loss averages attempts per over,
then overs within each fixture. CRPS sums squared CDF errors at integer
run thresholds; each fixture has equal weight. Intervals are conditional
on the historical fits and do not adjust for repeated archive use.

| League | Overs | CRPS change [95%] | Delivery log loss change [95%] | Joint pass |
| --- | ---: | --- | --- | --- |
| IPL | 11,478 | -.02317 [-.03165, -.01502] | -.002209 [-.003275, -.001145] | yes |
| BBL | 7,569 | -.00519 [-.01227, +.00201] | -.001366 [-.002471, -.000254] | no |
| CPL | 4,102 | -.01045 [-.02134, +.00066] | -.000662 [-.002720, +.001377] | no |
| PSL | 4,096 | -.02066 [-.03853, -.00325] | -.001187 [-.003158, +.000752] | no |
| SMAT | 1,275 | +.02530 [-.00029, +.05198] | +.006559 [+.002157, +.011570] | no |

IPL CRPS 2.49491 to 2.47174; delivery log loss 1.53963 to 1.53742.
These are distribution scores, not comparisons to the mean-only Ridge.
IPL marginal calibration (equal overs, not equal fixtures):

| Event | n | Control | Pressure | Observed | Pressure Brier | Pressure log loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 15+ runs | 11,478 | 11.41% | 11.84% | 13.43% | .10788 | .36006 |
| 0-4 runs | 11,478 | 18.33% | 18.30% | 18.37% | .14144 | .44926 |
| Dismissal | 11,478 | 28.26% | 28.46% | 28.25% | .19506 | .57697 |
| Below chase pace | 5,361 | 61.33% | 60.86% | 60.27% | .19048 | .56012 |

15+ frequency was also underestimated in BBL (8.29% vs 9.84%), CPL
(9.62% vs 12.51%) and PSL (10.73% vs 11.94%). This motivates testing
over-level dependence but does not establish bowler rhythm as the cause.
Matching an aggregate frequency does not establish conditional calibration.

### IPL final check

2018 final over 10, actual starter Chahar, 70/2. Forecast 6.07% for
15+, 18.48% for 0-4 and 18.18% any dismissal. Williamson expected
4.61 off-bat runs, 10.81% dismissal; Shakib 2.56, 7.87%. Observed 2
and 1 respectively, no dismissal. These are conditional on a starter,
not evidence that either batter should change tactics.

### Mechanics and limits

`over_kernel.py` tracks both ends, legal deliveries, illegal attempts,
free hit, team runs and wickets. Legal singles include byes; the residual
running class includes rare totals above three. Wide/no-ball branches
include illegal dismissals. The next legal ball after a no-ball excludes
ordinary dismissal branches and renormalizes; another illegal ball keeps
the free hit. No input identifies all exceptional crossings or historical
law variants. Team scores use recorded event totals even in chase-ending
events. Stop on reaching target, ten down or six legal balls. The numeric
recursion is deterministic for this model, not a complete rules engine.
Normalize the retained joint distribution after separately measuring mass
requiring a seventh illegal attempt. Maximum omitted probability across
both fits was .00330; the 2018 example omitted .00000129. Player rewards
accumulate only through visited transitions, not a joint batter score PMF.

Use pre-over pair, starter, experience and state throughout. Recorded
strikers choose the corresponding actor vector for delivery diagnostics
and training labels only. Single-attempt scores use the raw seven-class
softmax, not a free-hit-conditioned loss. No named future replacement,
future bowler change or refreshed pressure inside the over. Within-class
event splits pool previous years by league. Run-out end changes use
parity, not tracking. This is a simplified sequential model.

Measured median pressure recursion time was 5.66 ms on IPL, 2.76-3.33 ms
elsewhere, excluding model fitting and feature extraction, on a shared
machine. No sub-millisecond claim.

### Reproduce

After [phase-strike](phase-strike.md), with the same ZIPs, pinned Python
dependencies and `phase-strike-metrics.json`:

```sh
python boundary_audit.py
for league in ipl bbl cpl psl sma; do python distribution_study.py "$league"; done
```

`distribution-<league>.json` has scores in control/pressure order, each
CRPS then delivery loss. Calibration arrays: count, mean forecast,
observed frequency, Brier, log loss. The IPL example lists risks in
15+, 0-4, dismissal order, rewards as runs and dismissal by sorted ID
(Shakib, Williamson), and actor probabilities in `LABELS` order.
