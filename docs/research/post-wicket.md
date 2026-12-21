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

## Decision: a real-state miss, but no correction passes

Plan `557db98`. In 592 matches, 5,325 of 11,000 windows had a wicket.
301 had no further attempt before termination or the horizon. The
remaining 5,024 windows contributed 28,572 attempts (23,300 distinct)
and 1,358 repeat dismissals. The original design and event labels
matched all 189,264 historical training-panel attempts exactly before
splitting by year. Split-over evaluation uses the announced relief
bowler; at an over-start vacancy A assigns the new slot its neutral prior.

The original model forecasts 5.504% versus 4.753% actual per exposed
attempt: +0.751 percentage points [+.459,+1.033]. This discrepancy
exists on observed states, not just paths simulated in advance. Do not
subtract it from the earlier 1.76-point two-over gap: different units,
conditioning and denominators. A's expected runs per attempt were 1.265
vs 1.272, gap -.006 [-.027,+.014]. E predicts 1.242 and still overshoots
wicket frequency by .418 points [+.126,+.700].

| Arm | Wicket log loss | Seven-class log loss | Wicket rate | Runs/attempt |
| --- | ---: | ---: | ---: | ---: |
| A original | .207080 | 1.495137 | 5.504% | 1.265 |
| B timing | .207223 | 1.494825 | 5.264% | 1.250 |
| C incoming | .207340 | 1.494927 | 5.246% | 1.245 |
| D survivor | .207474 | 1.495039 | 5.213% | 1.246 |
| E pressure | .208369 | 1.497207 | 5.171% | 1.242 |

| Change | Wicket loss [95%] | Class loss [95%] |
| --- | ---: | ---: |
| E-A | +.001289 [+.000484,+.002167] | +.002070 [+.000396,+.003755] |
| B-A | +.000142 [-.000210,+.000507] | -.000312 [-.001112,+.000498] |
| C-B | +.000117 [-.000037,+.000274] | +.000102 [-.000528,+.000732] |
| D-C | +.000133 [+.000018,+.000255] | +.000112 [-.000230,+.000454] |
| E-D | +.000896 [+.000316,+.001502] | +.002168 [+.001111,+.003256] |

Both primary losses worsened despite improved marginal frequency.
Intervals describe reused seasons; secondary slices are not independent
tests. The largest step backwards was the pressure interaction block.

### Baseline calibration

| Slice | Exposures | A wicket % | Actual % | A runs | Actual runs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Immediate next attempt | 5,024 | 5.07 | 4.26 | 1.085 | 1.020 |
| Position 1 | 5,241 | 5.08 | 4.41 | 1.091 | 1.031 |
| 2-3 | 8,728 | 5.37 | 4.30 | 1.204 | 1.219 |
| 4-6 | 8,865 | 5.66 | 5.12 | 1.322 | 1.352 |
| 7-12 | 5,738 | 5.86 | 5.19 | 1.429 | 1.447 |
| Incoming on strike | 15,995 | 5.17 | 4.64 | 1.115 | 1.127 |
| Survivor on strike | 12,577 | 5.93 | 4.90 | 1.456 | 1.456 |
| Same over | 14,021 | 5.20 | 4.39 | 1.128 | 1.139 |
| Next over | 14,551 | 5.80 | 5.11 | 1.397 | 1.400 |
| First innings | 15,551 | 5.54 | 4.85 | 1.282 | 1.282 |
| Chase | 13,021 | 5.47 | 4.64 | 1.244 | 1.259 |
| Required <8 | 3,348 | 3.96 | 4.00 | 1.117 | 1.166 |
| Required 8 to <12 | 4,839 | 4.66 | 3.89 | 1.178 | 1.162 |
| Required >=12 | 4,834 | 7.32 | 5.83 | 1.399 | 1.420 |

Team wickets include non-striker run-outs. Role is the striker's relation
to the most recent dismissal, not necessarily the identity of the next
dismissed player. Position 1 can contain multiple illegal attempts.
Differences between groups are not evidence of a behavioral response.

### Reproduce

Run `python post_wicket.py` with the IPL archive. For event e in class k
use mass `p[k] * weight[e|k] * allowed[e]`, normalized over all events.
Count allowed run-outs on illegal deliveries, exclude prohibited free-hit
dismissals, and retain valid no-ball events. In the synthetic free-hit
case (dot .4, caught .3, wide run-out .1, no-ball .2), the allowed mass
is .7, wicket probability 1/7 and expected runs 3/7.

Local `post-wicket.json`: losses are wicket then class in A-E order;
delta/low/high follow comparison order above. Rates are forecast wicket,
forecast runs, observed wicket, observed runs. Gap intervals resample
whole fixtures and recompute exposure-weighted differences. Scores
weight fixtures equally, not by number of exposed attempts.
