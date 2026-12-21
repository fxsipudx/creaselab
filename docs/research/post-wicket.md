# Are next-attempt forecasts wrong on observed post-wicket states?

Before scoring: IPL 2018-26, regulation panel and annual delivery fits
from two-over E. No new simulated paths. Predict before each actual
attempt conditional on the now announced striker and bowler, not before
the over. No current outcome, future order or future bowling choices.
Keep A's training rows, including neutral replacement treatment. Fit
all arms on all earlier eligible attempts with the same scaled multinomial
ridge. Use prior-day player histories. No parameter search.

Primary evaluation: follow each of the 11,000 supported two-over starts
from its first observed wicket until the next dismissal inclusive or
the original horizon, whichever comes first. Include partial overs,
new bowlers and vacancies. No artificial attempts after absorption.
Repeated real attempts get one contribution per exposed window; report
unique deliveries and zero-opportunity windows. Keep known survivors
and use the neutral profile for missing slots. Condition on the actual
actor at each attempt. This is not a forecast from the original cutoff.

- A: original dynamic design, including over-start faced counts.
- B: add legal balls since most recent wicket in bands 0, 1-2, 3-5,
  6-11 (attempts at positions 1, 2-3, 4-6, 7-12). An illegal wicket
  resets the clock and subsequent illegal deliveries do not advance it.
- C: add incoming striker indicator, first ball and log prior non-wide
  balls faced since entry by that batter.
- D: add surviving partner on strike, log balls faced and interaction
  with timing. Track the surviving end even on a non-striker run-out.
- E: interact timing with chase, required rate >=12, at least four down
  and overs 16-20. All response features zero outside the 12-ball period.

Condition the predicted event law on free-hit eligibility and sum all
dismissal events, including illegal ones. Primary E-A: both binary team
wicket log loss and seven-class log loss need negative upper paired
95% endpoints. Equal attempts within match then equal matches; 10,000
paired whole-match draws within year, seed 42. Report adjacent changes,
per-attempt wicket and run calibration (event-weighted total runs), timing,
role, innings and required rate (<8, 8-<12, >=12), plus first-attempt
and same/next-over diagnostics. Test the baseline hazard gap on the
observed risk set separately. No selection on successful continuations,
causality, winner or production adoption. This study cannot alone separate
all sources of simulation error.
