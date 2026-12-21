# Do relative roles inside a starting XI improve opportunity forecasts?

Historical IPL development study, 2018-26, post-toss before play. No
skill, outcome or winner model changes. Reconstructed XIs are scorecard
proxies, not verified live announcements. Only the unordered starters,
date, and batting order of teams inferred from toss enter current inputs.

## Specification before scoring

- Primary unit: each decided match equally. For each reached innings,
  role (bat/bowl) and phase (overs 1-6, 7-15, 16-20), count legal balls
  by starter, retaining zeros. Score `-sum(actual share * log forecast)`
  conditional on at least one starter ball, then average cells within match.
  Keep partial phases. Incoming players never join that XI. Their balls
  are outside the denominator only for their role. This estimand still
  depends on which phases are reached and how they play out.
- A: uniform 1/11, sanity check only. B: each player's historical legal
  phase balls per appearance, normalized across starters. Include zero-use
  appearances from completed 20-over-format matches with regulation play.
  Decay counts and appearances with 365-day half-life. For <60 prior IPL
  legal balls in that role, add decayed SMAT, BBL, PSL, CPL and men's
  international T20 history. Smooth each role with one uniform appearance
  (phase lengths 36,54,30 divided by 11). Strict previous completion
  dates, no current substitutions or future lineup slots.
- C: B log shares as a fixed offset in a conditional softmax. Add within-XI
  relative rank of phase workload, rank of total workload, and phase rank
  times the number of starters above uniform phase workload. Use fractional
  midranks (1 best, 0 worst), crowding as a fraction of 11. Fit separately
  by role and phase on all earlier IPL years with equal match weighting,
  L2 penalty 0.5 times squared coefficient norm. Same inputs and fallback
  for B/C. No optimization of thresholds. This is competition for shares,
  not a constrained batting order or legal bowling schedule.
- Primary C minus B: require at least .005 nats improvement and paired
  95% upper endpoint below zero, 10,000 whole-match draws within years,
  seed 42. Also report B-A for scale. Secondary: first-innings phase
  count RMSE across all 11 starters on decided standard matches accepted
  by transitions with exactly 36/54/30 legal balls. Use scheduled phase
  length times earlier-year pooled starter fraction by role, phase and
  pre/post-2023 group (default one) for all models. Never use actual
  starter totals to predict counts. Descriptive role and era splits only.
