# Can we forecast actual bowling deployment?

Freeze before scoring. Same IPL first-innings regulation filters and
checkpoint validation as remaining-depth, after overs 6/10/15 (expected
592/591/590), annual 2018-26 tests, only earlier seasons for fitting,
earlier completed days for histories. Predict the starter of every
remaining over from the original cutoff, not a series of refreshed
one-step forecasts. Score only reached overs (including partial and
split overs); report unreached slots. No all-out prediction. Use the
reconstructed active fielding XI as of the cutoff, including unused
bowlers. Keep subsequent entrants outside that pool in a zero-mass OTHER
category and count them; use multiclass Brier, not clipped log scores.
No future substitutions, actual spell progression or scores as inputs.

- A nominal: remaining quota shares, no adjacency constraint.
- B legal: same ticket law conditioned on legal completion.
- R role control: historical phase, exact over and overall workload and
  phase rates in a standardized conditional logit.
- C behavioral: R plus use, spacing, quota and interactions with death,
  historical role and observed match pressure. Learn both on earlier
  reached one-step decisions 7-20 with available starters. Freeze score
  pressure at cutoff; update only the simulated spell state. R and C
  sample legal continuations, excluding dead ends. Full rotations assume
  no more substitutions or splits. Use 4096 paths per arm/checkpoint
  for B/R/C with deterministic keyed seeds; check both halves.

Primary: multiclass Brier on **later** decisions (exclude first forecast
slot). Average slots per cutoff, cutoffs per match, then matches equally.
Require C minus each of A, B and R negative with negative 95% upper
endpoint, both halves negative, and negative excluding 2026. Paired
10,000 whole-match bootstrap resamples within season, seed 42. Report
immediate, all, equal-slot, death, by cutoff and distance descriptively.
Audit quota and adjacency, and compare sampled B with exact workload.
No change to defaults or tactical valuation from this historical test.
