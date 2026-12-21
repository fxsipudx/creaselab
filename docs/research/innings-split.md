# Can an innings-specific adjustment preserve the chase forecast?

IPL development plan before scoring. Keep the first-par panel, annual
cutoffs, empirical event splits, dynamic propagation and scores. Reproduce
both A and E from first-par, including each innings separately.

- A: existing pooled dynamic control.
- B: previous shared environment refit E.
- C: separate fits. First innings uses E predictors and chases use A;
  same pooled pre-day component histories and event kernel.
- D: freeze A logits and slopes. Fit an additive seven-class correction
  only on first-innings attempts using centered, standardized rolling par,
  venue residual and 2023+ flag plus intercept. Use summed multinomial
  loss plus 100/2 times squared coefficients including intercept. Fit on
  prior years only, with the same prior-year model as offset. Chase
  corrections are identically zero, not a second estimate of A.
- Secondary: repeat D with each environment input alone, retaining the
  intercept, and an intercept-only adjustment to separate base-rate drift.

Primary D versus A requires first-innings paired 95% upper endpoints
below zero for both CRPS and 15+ Brier, smaller absolute 15+ frequency
error, and identical chase laws. Report B and C versus A, D versus B/C
and each singleton versus intercept. Equal matches, 10,000 paired draws
within year; calibration weights overs equally. Secondary diagnostics
cannot replace a failed primary. No tuning, substitution-rule attribution
or live promotion. Report retained-mass limitations and era splits.
