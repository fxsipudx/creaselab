# Does calibrating the independent wicket predictor help?

Pre-score final comparison on the existing IPL strike-hazard panels.
J (rule-aware joint), K (joint with nested intercepts), H (binary hazard)
unchanged. HK adds two logit offsets to H, penalized by half the sum of
squared offsets. Use one unique announced attempt per calibration row,
not repeat-window weights. Generate binary predictions for 2014 onward
using only earlier completed seasons. For each 2018-26 holdout Y fit
offsets on those independent predictions from 2014..Y-1 only. No search.
Exclude free hits from fitting these offsets and leave their event law
unchanged as in H. Apply the recent offset for <12 completed legal balls
since the latest wicket, including resets and over changes within paths.

Reuse strike-hazard draws, law, exposure definitions and bootstrap:
8,192 paired paths per window; 10,000 match resamples within season,
seed 42. Require reproduction of J/K/H scores to 1e-9. Primary HK vs
both K and H under equal-match and equal-exposure weighting: negative
upper 95% endpoints for post-wicket binary log loss and two-over 2+
wicket log loss. No positive point changes in all-attempt binary or
class log loss or run MSE, or in two-over CRPS or 25+ Brier. J and
era splits descriptive. Report aggregate frequencies separately.
If any gate fails, close the retrospective branch without further
variants or changing production; even a pass needs prospective evidence.
