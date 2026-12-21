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

## Results

Plan `a0fe906`. Strike-aware control reproduced within 1e-10 in all five
leagues, 28,520 supported overs in 1,736 matches. Each change is relative
to its named comparator, not a single cumulative model. Negative is better.

| Contrast | Team run MSE | Any dismissal loss | Batter run MSE | Batter dismissal loss |
| --- | ---: | ---: | ---: | ---: |
| B - A: correct historical deployment | -.01235 | -.000197 | +.00061 | +.000050 |
| C - B: individual phase deviations | +.02331 | +.000651 | +.00227 | +.000373 |
| D - C: deployment peers | -.00278 | +.000226 | -.00080 | +.000082 |
| S - A: shared nonlinear state | -.10255 | -.000459 | -.01525 | -.000276 |
| P - S: individual response | +.02898 | +.001059 | +.01032 | +.000666 |

No contrast passed the joint gate for either side, pooled or in any one
league. The primary P - S dismissal losses worsened: team 95% paired
interval [+.000370, +.001752], batter [+.000251, +.001105]. Both run MSE
intervals included zero. This particular estimate of individual response
did not generalize. It does not imply that all players behave alike.

Shared state improved pooled team run MSE [-.15899, -.04582] and batter
run MSE [-.02808, -.00230]. Team RMSE moved only from 4.46 to 4.45 runs.
Neither dismissal interval excluded zero. The existing control already
includes score rate, wickets, over, target pressure, balls faced, role
histories and opening strike. The improvements are incremental to those.
No separate attribution to recent wickets, scoring or threshold effects.

| League | S - A team run MSE | P - S team run MSE | P - S team dismissal loss |
| --- | ---: | ---: | ---: |
| IPL | -.17904 | +.00713 | +.000076 |
| BBL | -.0300 | +.00088 | +.000527 |
| CPL | -.1405 | +.04176 | +.001597 |
| PSL | -.1198 | +.07066 | +.002894 |
| SMAT | +.0990 | +.08981 | +.001841 |

## What changed at the crease?

Observed over 16 in supported chases with seven or more wickets in hand.
Required rate is measured at the end of over 15. Each fixture contributes
at most one observation. Boundary means at least one off-bat four or six,
excluding recorded non-boundaries. Dismissal intervals are Wilson 95%.

| Competition | Required rate | Matches | Mean runs | Any boundary | Any dismissal |
| --- | --- | ---: | ---: | ---: | --- |
| IPL | <8 | 96 | 8.99 | 75.0% | 25/96, 26.0% [18.3, 35.6] |
| IPL | 8 to <12 | 71 | 10.10 | 69.0% | 20/71, 28.2% [19.0, 39.5] |
| IPL | >=12 | 32 | 11.22 | 71.9% | 16/32, 50.0% [33.6, 66.4] |
| All | <8 | 236 | 9.22 | 72.0% | 56/236, 23.7% [18.7, 29.5] |
| All | 8 to <12 | 157 | 9.32 | 66.2% | 53/157, 33.8% [26.8, 41.5] |
| All | >=12 | 67 | 11.55 | 70.1% | 29/67, 43.3% [32.1, 55.2] |

The high-rate group scored more and lost wickets more often, but the
chance of at least one boundary did not rise monotonically. These are
different chases, not randomized pressure assignments. Targets, venue,
who survived, bowler selection and early finishes may all differ.
The archive does not measure intended shots or captain instructions.

## Reproduce

Run `python state_response.py` after [phase-strike](phase-strike.md) with
the same five archives and `phase-strike-metrics.json`. Output
`state-response-metrics.json` uses the table's metric order. Over-16
keys 9/10/11 correspond to the three increasing rate bands; values are
count, mean runs, dismissal fraction and boundary fraction. All fits use
earlier years, and history releases are strictly before the fixture day.
Paired intervals use 10,000 whole-match resamples within league/year,
seed 42. The six designs share all scored decisions. Prior player cells
use charged runs and credited wickets per attempt, not the future label;
the reference league cell has 100 prior attempts at 1.35 runs and .05
wickets per attempt. Phase peer groups break ties toward the earlier
band. No live model, winner ledger or tactical default is updated.
