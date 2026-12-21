# Which part of the IPL delivery representation helped?

One historical development ablation. Prior endpoints are known. Before
scoring the intermediate rungs, freeze the following comparison:

- Reuse the exact component study panel, six-class labels, pre-day par,
  historical exposures, six-year standardized multinomial fits, annual
  2018-26 test folds and equal match weights. No tuning or winner test.
- A: original two scalar phase ratings. B0 adds the same players' pooled
  scalar estimates (sum decayed residuals / (100 + sum decayed attempts)).
- B1: phase and pooled total runs minus five per original credited wicket,
  both roles on all attempts. Retain bowling-positive-for-suppression
  signs. Use B2's pre-day opponent correction, 365-day player decay,
  730-day phase and phase/innings/wicket context, canonical venue residual
  with 900 pseudo-balls, and 100/150 phase/context prior weights. Initial
  scalar mean 1 as in A. Scalar expected values are not probabilities:
  no [0,1] clipping.
- B2: original fixed-100 component model B. Require exact match losses for
  A and B2 against the saved endpoints. B2 changes which outcomes count
  and their denominators as well as dimension. B1-B0 changes timing and
  environment together. Neither contrast identifies a single causal effect.
- Only decision: B2-B1 mean natural log loss negative, upper 95% paired
  percentile endpoint negative (10,000 whole matches resampled within
  season, seed 42), negative after dropping any one year. A pass supports
  further research only. Earlier rungs, one-vs-rest binary losses and
  contributions to multiclass loss by realized label are descriptive.
  Preserve the actual legacy mapping: wicket before illegal, then legal
  total runs 0, 1-3 or 5, 4, 6+. These are not six pure batting outcomes.

## Decision: B2 passes the delivery research gate

Specification `b1ec302`. Both endpoint losses matched exactly for every
one of 607 IPL matches (145,178 attempts). A scored 1.385965 nats.

| Step | New loss | Change | Paired 95% interval | Seasons lower |
| --- | ---: | ---: | ---: | ---: |
| B0 - A | 1.385406 | -.000559 | [-.000786, -.000341] | 9/9 |
| B1 - B0 | 1.385249 | -.000158 | [-.000232, -.000081] | 7/9 |
| B2 - B1 | 1.377288 | -.007961 | [-.008756, -.007163] | 9/9 |

B2 improved 473 matches over B1. Omitting any single season left a
negative difference (-.008193 to -.007583). The final step represents
91.7% of the A-to-B2 change along this path. That percentage is not an
order-independent feature attribution. Different event definitions,
dimensionality and regularization effects remain bundled. This does not
establish winner skill or isolate why earlier moment shrinkage lost.

| Legacy event | Binary loss change B2-B1 | Multiclass contribution change |
| --- | ---: | ---: |
| Dot | -.001436 | -.005424 |
| 1-3 or 5 | -.004938 | +.005121 |
| 4 | -.000962 | -.002331 |
| 6+ | -.001324 | -.001675 |
| Wicket | -.000376 | -.000558 |
| Illegal | -.001841 | -.003094 |

Only the right column adds to the primary difference (before rounding).
It counts `-log p(class)` only on observations of that class, divided
by all attempts within match. Binary loss also counts `-log(1-p(class))`
on other outcomes. For 1-3 or 5, gains on those other outcomes more
than offset the increase on actual small-run outcomes. The diagnostic
does not isolate a causal effect of any input feature. Intervals treat
fits as fixed and ignore repeated players and repeated archive use.

Run `python -m unittest test_ability_ablation` and `python ability_ablation.py`
with the pinned environment and IPL ZIP. Generate missing endpoints first
with `python component_study.py`. Use `--saved` to specify another endpoint
match file and `--out` for a fresh results directory. The default
`ablation-results` contains match losses, event summaries and a manifest.
