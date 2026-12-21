# Can two hazard intercepts reduce repeat dismissals without hurting runs?

IPL development protocol, before scoring. Keep the connected two-over
control and original delivery training rows unchanged. Refit by held-out
year from 2014. For 2018-26 year Y calibrate exclusively on unique
attempts from 2014..Y-1 that were themselves predicted from earlier
years. Include observed over-start vacancies in calibration and evaluation,
not in base fitting. Use actual announced relief bowlers. All attempts
means regulation overs 7-20 with a valid preceding prefix. Also score
the original post-wicket risk set with its original overlap weights.

Scale every allowed dismissal event (including illegal run-outs) by
exp(offset) and renormalize the whole permitted law. Within each outcome
group, ratios are unchanged. Recent means fewer than 12 legal balls
since a wicket, including across overs. An illegal wicket resets the
clock. A unchanged; B global intercept; **C primary** separate clear
and recent intercepts; D global intercept plus slope correction on
logit(q); E common intercept, slope correction, recent deviation and
recent x required-rate >=12 deviation. Penalize summed binary negative
log likelihood with half the squared corrections times 1 for intercepts,
25 for slope and 100 for E group deviations (fixed partial pooling).
No search. Only A and C enter full connected replay.

Use paired whole-match bootstrap within year, 10,000 draws, seed 42.
Losses weight fixtures equally; calibration frequencies weight exposures.
Require smaller absolute post-wicket frequency gap and lower post-wicket
binary log loss (negative upper 95% endpoint), no point deterioration
in all-attempt wicket or class log loss or run MSE. End-to-end require
smaller absolute 2+ gap, negative upper endpoint on 2+ log loss vs
uncorrected connected and no point deterioration in CRPS or 25+ Brier.
Report CRPS vs disconnected and direct controls. Same two-over seeds,
8,192 paths and halves, 11,000 starts. Verify uncorrected score parity
to 1e-9. Point guardrails are not statistical noninferiority tests.
No promotion from secondary arms or changes to live systems.

## Result: smaller frequency gaps, neither primary loss gate passed

Plan `aa1f854`. Across 592 matches, C reduces the two-over 2+ wicket
gap from 1.760 to 0.980 percentage points (44%). The risk-set log loss
did not improve under the declared fixture weighting, and the two-over
loss interval crossed zero. Keep the original engine. This is not evidence
of a fully calibrated model.

| Eligible attempts | Count | Original % | Global B % | Separate C % | Actual % |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 98,623 | 5.612 | 5.487 | 5.485 | 5.486 |
| Clear | 51,550 | 5.406 | 5.285 | 5.493 | 5.492 |
| Recent | 47,073 | 5.837 | 5.707 | 5.476 | 5.479 |
| Repeat risk set | 28,572 | 5.504 | 5.381 | 5.162 | 4.753 |

Recent is 47.7% of regulation attempts in scope, not 25%. The last
row follows a specific first dismissal until repeat or horizon and
weights overlapping windows; it is not synonymous with recent. Across
the nine folds C's clear offset ranges +.0062 to +.0243 and recent
-.0842 to -.0541. Near-equality of pooled rates is observed, not ensured
by penalized out-of-season fitting.

Exploratory over-start vacancy check: 2,132 risk-set exposures in overs
starting one batter short after a final recorded delivery dismissal.
Original / C / actual: 5.776 / 5.421 / 4.597%. Other 26,440 exposures:
5.482 / 5.141 / 4.766%. The training mismatch is real, but most of the
aggregate excess remains outside this slice. These are descriptive rates.

| Model | All wicket loss | All class loss | Run MSE | Risk set wicket loss |
| --- | ---: | ---: | ---: | ---: |
| A | .2089653 | 1.5542784 | 2.7129661 | .2070803 |
| B | .2089722 | 1.5542857 | 2.7128985 | .2070847 |
| C | .2089417 | 1.5542549 | 2.7128644 | .2071536 |
| D | .2089495 | 1.5542636 | 2.7129139 | .2070307 |
| E | .2089405 | 1.5542543 | 2.7128965 | .2071067 |

Paired C-A changes [95%]: all-attempt wicket loss -.0000237
[-.0000953,+.0000506], class loss -.0000235 [-.0000956,+.0000510],
run MSE -.0001017 [-.0001993,-.0000022]. Post-wicket risk-set loss
+0.0000733 [-.0002000,+.0003628]. This last point change reverses to
-.0003811 if each exposed attempt is weighted equally instead of each
fixture. The primary estimand was not changed.

### Paired connected paths

| Metric | Original | C | C minus original [95%] |
| --- | ---: | ---: | ---: |
| CRPS | 3.619440 | 3.619005 | -.000436 [-.001425,+.000532] |
| 25+ Brier | .127037 | .126998 | -.000039 [-.000089,+.000011] |
| 2+ wicket log loss | .366034 | .365532 | -.000502 [-.001108,+.000123] |

2+ forecast 14.106% to 13.325%, observed 12.345%; any wicket 48.799%
to 48.773%, observed 48.409%. C CRPS remained .144402 below the direct
control and .006663 below disconnected on point estimates only. Both
simulation halves favored C on all three pooled metrics. Maximum dropped
path fractions .4395% and .4272%. All six original scores reproduced
within 1e-9 overall and by innings. The second replay matched exactly.

| Innings | 2+ original / C / actual % | Equal-match 2+ loss change [95%] |
| --- | --- | --- |
| First | 14.24 / 13.45 / 13.00 | +.000329 [-.000763,+.001479] |
| Chase | 13.96 / 13.19 / 11.61 | +.000617 [-.000639,+.001951] |

**Weighting check.** The pooled mean weights each fixture once, splitting
that weight according to eligible windows per innings. Separate means
give equal weight within 579 and 571 fixtures respectively. They cannot
be averaged to recover the pooled estimate. Reconciled sums/counts per
fixture. With equal windows, 2+ loss changes are -.000781 first, -.001161
chase and -.000961 pooled. Do not infer robust improvement across views.

### Math and scope

Given permitted mass q on dismissal events, scaling these events by
exp(a) divides the resulting measure by 1-q+q exp(a), yielding
expit(logit(q)+a). Within-group ratios survive even for mixed illegal
classes. Runs need not retain their unconditional mean. A wicket in
over one keeps the clock recent for every remaining simulated attempt;
otherwise legal deliveries advance the pre-window age across the boundary.

The Taylor expression is a constant-probability approximation, not an
upper bound. For two examples labelled 0,1 the predicted positive
probabilities (.9,.1) and (.1,.9) have identical means but losses
2.302585 and .105361. For the historical mean rates alone, constant
Bernoulli KL is about .000567. 29/(2*23000) is .000630; neither this
heuristic nor the raw coefficient count estimates effective variance for
penalized, dependent data. Over-start cells update at the boundary, not
instantly after a wicket. Only local falls and other path variables
change within an over. No behavioral explanation is identified.

Run `python hazard_calibration.py` after post-wicket and two-over. Local
`hazard-calibration.json` uses A-E for deliveries (wicket loss, class
loss, run MSE, predicted/actual wicket and predicted/actual runs), and
original/C for paths (original metric order, observed 2+ indicator,
then the first three losses for each half). Scores are match-weighted;
rates are exposure-weighted. Intervals condition on fits and sampled paths.
