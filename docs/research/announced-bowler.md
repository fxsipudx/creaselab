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
