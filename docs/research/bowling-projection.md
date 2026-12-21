# Bowling allocation D: one historical development test

Keep B and C histories, fallback, annual fitting, match weights and all
observed IPL cells fixed. Reconstruct C for all three phases in each
innings from pre-play inputs before selecting reached phases for scoring.
Verify saved B and C on all reached cells. Batting unchanged.

- Project C's bowling counts (phase share times budget) by minimizing
  generalized KL(D || C) subject to phase budgets, positive entries,
  at most 24 per starter and phase caps 18/24/18. These are marginal
  limits, not an over-by-over schedule. No tuned model parameters.
- Retain the original first-innings budget (earlier-year full matches).
  For second innings use the fraction of actual legal balls bowled by
  starters among previously completed decided IPL chases separately per
  phase, before vs since 2023, times scheduled length. Exclude same-day
  completions. Default to one with no observations. No current substitute
  identity, phase reach, match length or realized count as input. The
  budget assumes full phase length, not an uncensored chase forecast.
- Four gates: all projected innings pass caps and budget checks to 1e-7;
  lower starter bowling phase count RMSE than both B and C on the original
  full first innings; bowling share loss no higher than either on the
  original reached starter cells, equal match weight; both comparisons
  still pass without 2026. Report paired within-year match bootstrap
  intervals for D-C loss and MSE (10,000 draws, seed 42); gates are on
  point estimates. No parameter search, winner changes or live promotion.
