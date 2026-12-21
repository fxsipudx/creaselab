# Do players differ predictably in how they respond to match state?

Development plan before fitting. Same supported, observed starters, dates,
strike inference, annual refits, labels and paired bootstrap as phase-strike.
Reproduce strike-aware B as A. Keep deployment and state tests separate.

- B vs A: replace flat ability by pooled pre-day phase residuals with 100
  zero prior attempts. No target-phase deviation.
- C vs B: append each role's target-band minus pooled residual, shrunk with
  100 attempts. Fit separate weights instead of forcing the previous blend.
- D vs C: append bowler peer deviation by dominant prior usage band, pooled
  over other bowlers with at least 60 attempts in total. Weight by target
  band exposure, shrink with 500 zero attempts. No future role labels.
- S vs A: add shared nonlinear state. Define cells by middle/death,
  0-3 vs 4+ down, and first innings vs chase needing <8, 8 to <12 or
  >=12 per over. Include last-over runs and dismissals, and interactions
  of wickets with required rate and phase.
- P vs S: append each participant's same-cell history net of league cell
  averages and the player's general phase residual. Use earlier completed
  days only, on the same eligible (including thin) training prefixes.
  Within each band, center each player's cell residual on their residual
  across all cells. Shrink with 100 attempts. Test this block jointly;
  no player ranking or retrospective threshold search.

Primary question P vs S. Require both upper 95% paired endpoints negative
for team advancement (run MSE, any dismissal log loss); separately both
individual endpoints for batter advancement. Report the same rule for
secondary contrasts and per league, not independent confirmations. Show
raw over-16 chase outcomes at 0-3 down by required rate, including boundary
and dismissal frequencies, as description only. No inference of intent,
captain quality or unplayed bowling outcomes. No deployment.
