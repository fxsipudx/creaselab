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

## Decision: share test passed, do not deploy count forecasts

Local specification `a910998`. IPL 2018-26, 601 decided matches, 7,126
reached innings/role/phase cells. Two had no starter balls and no share
loss. The same rosters, phase lengths and historical fallback applied
to B and C. In 2023-26, nonstarters faced 4,596 and bowled 4,518 of
66,162 legal deliveries. These counts include all replacements.

| Match-weighted loss | Uniform A | Prior B | Competitive C |
| --- | ---: | ---: | ---: |
| Overall | 2.397895 | 1.777529 | 1.769895 |
| Batting | 2.397895 | 1.909095 | 1.903069 |
| Bowling | 2.397895 | 1.645829 | 1.636585 |
| 2018-22 | 2.397895 | 1.794962 | 1.787442 |
| 2023-26 | 2.397895 | 1.758583 | 1.750824 |

C minus B: -.007634 nats, paired 95% interval [-.008685, -.006612].
C scored lower in 445 matches and in all nine annual means. B minus A:
-.620366 [-.629693, -.610885]. These intervals condition on the fitted
models; repeated players and dependence across games are not modeled.
Log loss is not a standalone calibration test. This is not evidence
about winners, the value of external data alone, or causal slot effects.

In the 561 standard full-length first innings, count RMSE per starter
per phase was 6.05724 / 4.43203 / 4.43166 balls. B to C: batting
5.32937 to 5.32538, bowling 3.29904 to 3.30447. As a post-hoc check,
the same subset still showed lower share loss (1.762915 to 1.756471).
Cross-entropy and squared count error reward different changes.

**Feasibility check (post-hoc):** sum each bowler's predicted share
times forecast starter budget over all three phases, using the same
561 innings. B exceeded 24 balls in 276 of 6,171 starter projections
(194 innings); C in 688 (450 innings), maximum 32.78. Neither estimates
feasible marginal workloads. Test constrained joint phase allocation
against both before using these quantities as player weights. Do not
clip and silently discard the excess or retune this run.

## Reproduce

With all six Cricsheet archives in `eras.FILES`, run
`python -m unittest test_opportunity` then `python opportunity_study.py`.
The fresh `opportunity-results` directory (or `--out PATH`) contains
predictions, metrics and a hash manifest. Role 0 is batting, 1 bowling;
innings and phase are zero-based. Each row retains all eleven starter IDs
in sorted order, historical cutoff, phase budget, actual counts and the
two nonuniform forecasts. Starter identity reconstruction is retrospective.
