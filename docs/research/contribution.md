# First-innings contribution bridge: one development test

Can fixed B2 delivery-rate differences weighted by remaining opportunities
improve the rolling-par-scaled resource estimate? No winner fits, tuning,
or live promotion. Freeze before scoring.

- IPL 2018-26, every first innings admitted by `transitions`, including
  early all-outs and eligible no-results. Post-toss before ball one, then
  immediately after legal balls 36/60/90 if reached. Use full records only
  for eligibility, retrospective starter reconstruction and labels. Score
  runs still recorded and team wickets still lost. Verify saved in-play
  baseline and observations exactly. Wicket baseline: same annual resource
  dynamic program with unit reward per dismissal instead of runs.
- Refit the frozen B2 recipe annually on the preceding six years; learn
  total runs, team wickets and legal indicator per class and phase from
  first innings in those training years. Divide probability-weighted
  runs and wickets by probability-weighted legality, including wicket on
  illegal attempts. This is a fixed-state rate, not a path simulation.
- For each role and remaining phase compare each player's residual
  vector to zero against a zero-residual opponent. Hold current wicket
  bucket, pre-day par, observed batter balls faced (zero for batting
  against a neutral batter), player exposure and training-median opponent
  exposure fixed. Use the same pre-day profiles throughout the match.
- Recreate opportunity C for all phases and original annual budgets
  without adding void matches to training. Project bowling afresh on
  remaining phases, counting distinct overs used, 24-ball quota and
  alternating-over phase caps including every bowler in the previous
  over. Keep unallocated substitute budget neutral. Replace an outgoing
  player's slot only when announced in the observed prefix; inherit its
  share, not its ability. Marginal constraints, not an exact schedule.
- Batting: remove dismissed, substituted and currently retired players;
  restore retired hurt only on observed return. Reserve half of each
  future legal ball per known active batter weighted by survival under
  prior phase wicket hazard per legal ball (half the balls faced).
  Allocate residual starter budget by C among waiting players; if none,
  use the active pair. Never read the next batter after a wicket.
- Four sums: batting and bowling changes in runs and wickets, weighted
  by allocated legal balls. Add directly to the corresponding baseline,
  floor runs at zero, bound wickets to remaining wickets; zero at all-out.
  No learned bridge coefficient. Full phase budgets ignore future early
  termination; baseline resource values already allow all-out.
- Equal matches, mean squared error across reached checkpoints per match.
  Primary: lower run MSE with paired 95% upper endpoint below zero,
  lower run MSE without 2026 and no worse wicket MSE. Whole-match
  bootstrap within year, 10,000 draws seed 42. Wicket interval, individual
  checkpoints and 36/60/90-only RMSE descriptive. No reruns for selection.
