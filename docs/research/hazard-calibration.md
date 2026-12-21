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
