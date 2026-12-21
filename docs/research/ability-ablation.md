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
