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

## Decision: preserve A

Plan `15f6219`. Across 592 matches the A and B score pairs reproduced
first-par within 1e-9 in each innings. D preserved every normalized joint
run/wicket cell exactly across 5,361 chase overs (572 fixtures). The
first-innings frequency gap narrowed but both score intervals cross zero.
All results are retrospective on repeatedly used seasons.

| First innings, 6,117 overs in 579 fixtures | CRPS | 15+ Brier | 15+ | 0-4 |
| --- | ---: | ---: | ---: | ---: |
| A pooled dynamic | 2.509411 | .113556 | 13.50% | 19.06% |
| B shared environment | 2.505698 | .113294 | 14.62% | 18.39% |
| C separate | 2.509045 | .113493 | 15.29% | 17.92% |
| D first-only offset | 2.508435 | .113465 | 15.52% | 18.16% |
| Observed | | | 15.14% | 17.69% |

| First-innings change | CRPS [95%] | 15+ Brier [95%] |
| --- | ---: | ---: |
| D-A | -.000977 [-.007782, +.005826] | -.000091 [-.000746, +.000548] |
| B-A | -.003713 [-.008384, +.000999] | -.000262 [-.000683, +.000160] |
| C-A | -.000366 [-.007316, +.006784] | -.000063 [-.000664, +.000538] |
| D-B | +.002736 [+.000103, +.005334] | +.000171 [-.000116, +.000445] |
| D-C | -.000610 [-.004267, +.002984] | -.000028 [-.000374, +.000301] |

Lower is better. C came closest to the overall first-innings 15+ rate
but hurt chase Brier relative to A: +.000316 [+.000116, +.000519].
Chase CRPS change was -.001332 [-.005780, +.002936]. B is the environment
block alone, not the earlier full surplus/slope refit.

## Secondary diagnostics

| First-only input vs intercept | CRPS change [95%] | 15+ Brier change [95%] | 15+ forecast |
| --- | ---: | ---: | ---: |
| Rolling par | +.000402 [-.005645, +.006435] | +.000069 [-.000517, +.000633] | 15.38% |
| Venue | -.001596 [-.003141, -.000061] | -.000165 [-.000306, -.000026] | 13.56% |
| Era | -.001625 [-.005914, +.002635] | -.000061 [-.000462, +.000325] | 14.49% |

The intercept-only rate was 13.50%. Venue improved both scores at nominal
95% levels without materially correcting the overall frequency. Rolling
par moved the mean substantially without improving either score. These
are separate additions, not unique contributions to the joint refit.
No adjustment for multiple comparisons. Venue merits independent testing.

| 15+ by era | Overs | A | B | C | D | Observed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First 2018-22 | 3,152 | 11.75% | 11.88% | 12.28% | 12.41% | 12.40% |
| First 2023-26 | 2,965 | 15.37% | 17.53% | 18.48% | 18.82% | 18.04% |
| Chase 2018-22 | 2,821 | 9.42% | 9.41% | 9.45% | 9.42% | 9.57% |
| Chase 2023-26 | 2,540 | 14.03% | 13.76% | 14.33% | 14.03% | 13.58% |

The modern first-innings D-A Brier change was slightly adverse (+.000029).
The era feature has no historical variation for the 2023 fit. It does
not identify a causal effect of Impact Players.

## Reproduction

After [first-par](first-par.md), run `python innings_split.py`. Local
`innings-split.json` lists score pairs as CRPS then 15+ Brier. The final
example lists A/B/C/D/intercept/par/venue/era/observed. Profiles and
events follow [dynamic-over](dynamic-over.md). The added seven logits
are constant over each first-innings over, shared by all actors; path
updates continue through the original dynamic slopes. The adjustment
uses prior-year in-sample logits, not cross-fitted residuals. Maximum
mass omitted beyond six illegals was 0.55% A, 1.23% B, 0.76% C, 1.31% D.
Scores condition on retained mass; inspect extreme cases before live use.
