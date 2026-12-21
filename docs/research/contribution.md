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

## Decision: do not advance the direct sum

Protocol `123e704`. 592 matches, 2,367 states. The run MSE difference
(bridge minus baseline) was +1.449 squared runs, paired 95% interval
[-11.070, +13.878], +3.218 excluding 2026. Five of nine annual means
favored the bridge. Wicket MSE changed by -.0511 squared wickets
[-.1003, -.0018], -.0536 without 2026. This secondary improvement is
not a winner test. Intervals condition on fits and reused seasons, not
future player pools or repeated model selection.

| RMSE | Runs baseline | Runs bridge | Wickets baseline | Wickets bridge |
| --- | ---: | ---: | ---: | ---: |
| All | 24.3623 | 24.3920 | 1.8045 | 1.7903 |
| Pre-play | 32.8189 | 32.8012 | 2.1113 | 2.0975 |
| 36 | 25.5035 | 25.6322 | 1.8541 | 1.8305 |
| 60 | 21.2093 | 21.2303 | 1.7265 | 1.7136 |
| 90 | 13.7675 | 13.7223 | 1.4639 | 1.4586 |
| Live only | 20.7667 | 20.8200 | 1.6892 | 1.6747 |

Post-hoc arithmetic: for run adjustment d and baseline residual e
(actual minus baseline), mean d squared was 13.988 and twice mean d*e
was 12.539. The adjustment tracked some residual variation but its
squared cost outweighed that alignment. Mean d was +1.278 runs. This
does not identify a cause or justify selecting a new coefficient here.

### Checks and limitations

- Exact replay: 607 B2 match losses, 7,126 reached opportunity rows and
  1,775 live resource predictions/labels. Generate unreached phases and
  forecast the eligible no-result fixture without training on its outcome.
- The archive includes 68 wicket-class attempts that are also illegal.
  A ratio of expected rewards to legal balls allows for this overlap,
  not state changes after an extra or the effects of a free hit.
- In `1426289`, MK Pandey was batting before the replacement record
  appeared in innings two. The initial implementation missed his active
  share. The prefix audit correction reserved it without guessing which
  starter left. Only balls 60 and 90 in that match changed; the initial
  run MSE delta was +1.458. At 60 other checkpoint observations just
  one batter was known after a wicket. No future name was filled in.
- The bridge holds the current wicket bucket and observed balls faced
  fixed, with zero balls faced for a neutral batter in a bowler comparison.
  It does not simulate lineup interactions or future wickets, recalibrate
  the additive effects, or adjust remaining phase lengths for an all-out.
  The comparison does not refute player ability or validate live serving.

Run `python -m unittest test_contribution` then `python contribution_study.py`
with the six archives and the original `opportunity-results/predictions.json`,
`resource-level-results/remaining.json`, `ablation-results/matches.json`
from the corresponding studies. Use `--out` for a fresh directory.
`contribution-results` contains a manifest, metrics and per-state records.
Vectors are [runs, wickets]; effects rows are batting then bowling,
both signed from the batting innings' perspective. RMSE rows are baseline
then bridge. Only the `all` gate determines the decision.
