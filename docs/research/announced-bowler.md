# Does the announced bowler's performance history improve next-over scoring?

Before scoring: IPL first innings, same regulation and prefix checks as
[deployment](deployment.md), every reached over 7-20 in 2018-26. Use
only earlier seasons for annual fitting, histories through completed
earlier dates. After a valid prefix take only the first delivery's
bowler as the announced starter. No subsequent assignments, actual
striker or vacancy replacement. Target total runs until over or innings
ends, including extras, partial and split overs. Retain thin histories.

Nested standardized features:

- A scoreboard: over indicators, score rate, wickets and square, last
  over runs/wickets, vacancy, rolling par, venue and era.
- B add symmetric pair faced counts and phase-adjusted batting rates
  (neutral missing partner).
- C add starter role: overall, phase and exact-over workloads, phase
  share, reliability, current spell usage and rest. No bowling outcomes.
- D add starter performance: historical charged-run and credited-wicket
  residuals vs pre-day phase norms, pooled and phase-specific with
  100-attempt shrinkage. No current-match bowling outcomes.
- E add four interactions: D phase rates times death and times fresh
  pair (vacancy or either batter yet to face).

Primary D minus C team run MSE, ridge alpha 100, predictions floored at
zero. Require negative upper paired 95% endpoint and negative change
excluding 2026. Average overs within match then matches equally; 10,000
whole-match resamples within year (seed 42). Report equal-over, middle,
death and 60+ prior starter attempts as sensitivities. Secondary: binary
logistic any team wicket Brier, multinomial over-run distribution CRPS
and Brier at 10+ and 15+ (C=.01). Other adjacent changes descriptive.
No tuning or action prices; this is the incremental value of historical
rates given deployment role, not random assignment of the bowler.

## Decision: D passes for next-over team scoring

Plan `4ca371d`. In 592 matches and 8,221 starts, D-C MSE was -.12794
[-.20579,-.05347], -.13602 excluding 2026, and -.12981 [-.20745,-.05529]
under equal-over weighting. This is a .014-run reduction in RMSE, not
runs saved by choosing a different bowler. No supported improvement
in the probability of any team dismissal. Retain D as a research input
for testing whether over order matters, not as a live tactical ranking.

| Model | RMSE | Adjacent MSE change [95%] | CRPS | Wicket Brier | 10+ Brier | 15+ Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A scoreboard | 4.64416 | - | 2.56678 | .201310 | .221075 | .116950 |
| B batting | 4.63093 | -.12271 [-.21408,-.03020] | 2.55526 | .200278 | .219993 | .115992 |
| C role | 4.62209 | -.08174 [-.12627,-.03793] | 2.54982 | .200541 | .219441 | .115879 |
| D performance | 4.60823 | -.12794 [-.20579,-.05347] | 2.53981 | .200525 | .218336 | .115517 |
| E interactions | 4.60952 | +.01181 [-.01135,+.03522] | 2.54031 | .200584 | .218387 | .115561 |

D-C CRPS -.010006 [-.014386,-.005740]; 10+ Brier -.001106
[-.001710,-.000519]; 15+ Brier -.000362 [-.000656,-.000076];
wicket Brier -.000016 [-.000120,+.000088]. The mean and distribution
are separate fits. Secondary intervals are not multiplicity-adjusted.

| Sensitivity | Overs | Matches | C RMSE | D RMSE | D-C MSE [95%] |
| --- | ---: | ---: | ---: | ---: | ---: |
| 7-15 | 5,320 | 592 | 4.25054 | 4.23924 | -.09598 [-.17929,-.01275] |
| 16-20 | 2,901 | 590 | 5.23432 | 5.21671 | -.18406 [-.33283,-.03795] |
| 60+ prior attempts | 7,617 | 592 | 4.61990 | 4.60337 | -.15242 [-.23698,-.07104] |
| Fewer than 60 | 604 | 220 | 4.99113 | 5.01903 | +.27932 [-.01581,+.59844] |

The thin group has no established benefit; its point change goes the
other way. Do not infer a hard threshold or a difference between phases
from these splits. The archive includes 25 partial overs, seven split
overs, 370 vacancies and one starter outside the cutoff XI. The starter
is a proxy for an announcement. No subsequent relief bowler, final
length or future striker enters the design. Partial totals are not
rescaled. Role uses workload through the previous day plus observed
current spell use/rest; role itself can reflect ability. Intervals
condition on annual fits and cluster by fixture, not by repeated player.

### Post-hoc negative control

Hold the fitted D coefficients and all A-C features fixed. Permute
only the four past-performance features across held-out over slots
within match and phase. Average squared loss exactly: each slot receives
each donor once in expectation, clipping each forecast separately.
The resulting MSE was **+.10839** relative to C instead of -.12794.
This breaks the pairing of starter and performance and can also break
role/ability correlations. It is a diagnostic, not a randomization
p-value, deployable forecast or causal test.

Run `python announced_bowler.py` with the IPL archive. Local
`announced-bowler.json` reports A-E rows, consecutive differences
B-A through E-D and metric columns MSE, any-wicket Brier, run CRPS,
10+ and 15+ Brier. First-innings results do not extend to chases or
prove that preserving order improves multi-over forecasts.
