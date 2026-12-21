# Can we distinguish phase specialization from strike opportunity?

Development plan before scoring. Keep the over-scenarios panel, thresholds,
annual training windows, estimators and match bootstrap unchanged. Require
flat B parity with saved scores. No direct encounter features.

Compare B, phase only, strike only and both. Freeze per-match baselines
before its start day using completed earlier fixtures only. For overs
1-6, 7-15 and 16-20 separately, subtract league charges and credited
wickets per attempt (100 prior attempts at 1.35/.05) from each historical
attempt. These are usage bands, not field regulations. For each role shrink
pooled residuals with 100 zero pseudo-attempts, then shrink target-band
residuals with 100 pseudo-attempts at the pooled estimate. Preserve band
exposure; zero observations are extrapolation, not specialist evidence.

Infer strike from clean final-ball off-bat parity; abstain on dismissals,
extras and flagged exceptional running. Use +1/-1/0 on batter rows and
zero on the team row. Audit against the next recorded striker as a label
only. Do not discard mistakes. Report actual attempts faced excluding wides.

Advance phase only if both team MSE and dismissal log loss improve with
paired upper 95% endpoints below zero versus B. Advance strike separately
on the two equivalent individual endpoints versus B. Report combined
versus B as a diagnostic. Score pooled and by competition. No tuning,
no rollout or action ranking; only measured choices have labels.

## Decision

Specification `e50799f`. The original B scores reproduced within 1e-10
on 28,520 supported overs in 1,736 matches. Changes below are versus B,
lower better. Each pair of columns tests a separate intervention.

| League | Phase: team MSE | Phase: dismissal loss | Strike: batter MSE | Strike: dismissal loss |
| --- | ---: | ---: | ---: | ---: |
| IPL | +.05983 | +.000358 | -.53101 | -.002368 |
| BBL | +.00233 | -.000259 | -.47780 | -.003682 |
| CPL | +.17823 | +.001169 | -.39952 | -.002120 |
| PSL | +.04298 | -.001659 | -.40412 | -.002622 |
| SMAT | -.06939 | +.000517 | -.49138 | -.000859 |
| Pooled | +.05036 | +.000001 | -.47219 | -.002567 |

Phase failed both-endpoint advancement in every league. Pooled team MSE
rose from 19.90332 to 19.95368, paired 95% interval for change
[+.00722, +.09402]. Dismissal loss change interval [-.000548, +.000551].
Do not use this adjustment to optimize a rotation. This tests a specific
pooled-to-phase shrinkage rule, not whether specialization exists.

Strike passed for individual outcomes in all but SMAT, where the dismissal
interval includes zero. Pooled individual MSE fell from 15.08633 to
14.61414 (change interval [-.52322, -.42033]); dismissal loss fell from
.430842 to .428275 (change interval [-.003167, -.001962]). Team estimates
are unchanged by construction. With both features the individual changes
were -.46596 and -.002221, and team changes matched phase alone.

In this supported, two-survivor subset, strike was inferred in 28,108
overs (98.56%) and matched the next recorded striker in 28,101 (99.975%
of inferences). Five discrepancies had the same two batters in reverse
order and two showed a different pair. Keep all seven. The data cannot
distinguish every end change, retirement or recording error. The inferred
starter and partner faced 3.20 and 2.28 non-wide attempts on average;
partial overs and incoming batters account for some missing exposure.

## 2018 final, over 10

Williamson took a single at 8.6 and was inferred to face 9.1. With
Chahar starting, strike alone moved Williamson's expected runs from
3.59 to 4.19 and Shakib's from 2.86 to 2.26. Estimated dismissal risks
became 11.71% and 8.99%. The pair actually faced four and two deliveries.
This is about opportunity, not recommending a change of strike.

| Bowler | Prior attempts 1-6 / 7-15 / 16-20 | Flat team runs | Phase challenger |
| --- | --- | ---: | ---: |
| Chahar | 255 / 44 / 0 | 6.95 | 7.12 |
| Ngidi | 79 / 6 / 54 | 6.39 | 6.72 |
| Bravo | 222 / 1,150 / 1,050 | 7.34 | 7.28 |
| Thakur | 195 / 181 / 158 | 7.52 | 7.40 |
| Karn Sharma | 160 / 862 / 63 | 7.10 | 7.52 |

No death observations for Chahar means a death estimate comes entirely
from the pooled prior. The original 60-attempt guard covers overall role
exposure only. A two-bowler swap at fixed future states cancels in the
unclipped flat linear run model. This does not establish equivalence for
different replacements, nonlinear dismissal probabilities, or uncertain
future states. No value for preserving a death over has been identified.

## Reproduce

Use the [original scenario prerequisites](over-scenarios.md). Keep
`scenario-metrics.json` as the reference (run `python scenario_study.py`
if absent). Run `python phase_strike.py` for `phase-strike-metrics.json`.
Metric order: team MSE, team dismissal loss, batter MSE, batter dismissal
loss. Intervals use 10,000 fixture draws within league/year, seed 42.
`python over_scenarios.py --final --strike` uses the strike feature;
`--phase` independently enables the failed research challenger. Both flags
also work with `--input`. Default predictions stay on flat B.
