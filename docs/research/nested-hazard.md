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

## Decision: close this branch without promotion

Protocol `ec925d4`. Four of eight primary comparisons passed. HK beat
K for two-over 2+ loss under both weightings, but neither post-wicket
comparison with K cleared zero. HK vs H passed both exposure-weighted
checks and neither match-weighted check. A better score does not imply
that the mean dismissal frequency is correct.

| Primary log loss, HK minus control | Equal matches [95%] | Equal exposures [95%] |
| --- | ---: | ---: |
| Post vs K | -.000151 [-.000367,+.000060] | -.000123 [-.000268,+.000020] |
| Post vs H | +.000074 [-.000200,+.000366] | -.000383 [-.000577,-.000180] |
| 2+ vs K | -.000579 [-.001021,-.000171] | -.000338 [-.000656,-.000027] |
| 2+ vs H | -.000566 [-.001183,+.000071] | -.001022 [-.001583,-.000448] |

Across 592 fixtures, 98,623 attempts, 28,572 post-wicket exposures
and 11,000 starts. Losses below weight matches equally. Frequencies
weight exposures equally.

| Model | All wicket loss | All class loss | Run MSE | Post wicket loss | CRPS | 25+ Brier | 2+ loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| J | .208965 | 1.554278 | 2.712966 | .207080 | 3.619361 | .127024 | .366030 |
| K | .208942 | 1.554255 | 2.712864 | .207154 | 3.618916 | .126984 | .365505 |
| H | .208949 | 1.554266 | 2.712623 | .206929 | 3.619627 | .127084 | .365493 |
| HK | .208923 | 1.554240 | 2.712516 | .207003 | 3.618891 | .127004 | .364927 |

The 25+ Brier change vs K was +.00001994 per match and +.00001039
per exposure. All-attempt exposure-weighted binary and class losses
also rose by .00000505 and .00000844 vs K. These miss point guardrails,
not evidence of certain harm. All guardrails vs H passed.

| Frequency (%) | J | K | H | HK | Observed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Wicket per attempt | 5.612 | 5.485 | 5.631 | 5.494 | 5.486 |
| Post-wicket repeat risk per attempt | 5.504 | 5.162 | 5.491 | 5.146 | 4.753 |
| 2+ per window | 14.123 | 13.342 | 14.133 | 13.318 | 12.345 |
| 2018-21 2+ | 13.263 | 12.419 | 13.247 | 12.385 | 12.160 |
| 2022-26 2+ | 14.716 | 13.978 | 14.745 | 13.961 | 12.473 |

HK vs K equal-match 2+ log loss rose .000278 in 2018-21 and fell
.001146 in 2022-26. HK CRPS was 3.450648 and 3.730423 respectively.
Era comparisons are descriptive; no period was selected after scoring.
The confidence intervals condition on historical fits and sampled paths.

### Reproduction

Run `python nested_hazard.py` after the strike-hazard replay. The binary
fit's own non-free held-out logits z enter each stratum's score equation
`sum(sigmoid(z + a) - y) + a = 0`. Clear offsets ranged from +.00266
to +.02136 and recent offsets from -.08494 to -.05589. The free-hit law
is unchanged, and qualifying illegal dismissals reset the clock. The
maximum rejected-path fraction for HK was .00390625. Prior original/J/K/H
scores reproduced within 1e-9 on all panels under both weightings.
Local `nested-hazard.json` uses the [strike-hazard](strike-hazard.md)
column order, appends HK, then appends HK-J, HK-K, HK-H contrasts.
Any future comparison requires new prospective evidence.
