# Does past bowling performance forecast the next 60 attempts?

Freeze before scoring. The [IPL bridge](league-bridge.md) did not benefit
from league-specific transfer slopes. Test repeatability within competition
before proposing another transfer model. This is retrospective, not an
untouched holdout.

For IPL, BBL, CPL, PSL and SMAT separately, take the first recorded 30,
60, 120, 240 and 480 bowling attempts per registry ID (both innings,
including illegal deliveries, excluding super overs). One landmark per
player/league/threshold. Target the mean charged-run residual on the next
60 attempts, and secondarily credited wickets. Each attempt is centered
on its own league and phase norm from completed earlier dates, as in the
bridge. Later norms are for scoring labels only. Outcomes are deviations
per attempt, not economy rates. Do not use future roles as inputs.

Evaluate landmarks from 2018 with at least 365 calendar days of archive
follow-up. Only use attempts within 365 days of the landmark. Count all
eligible landmarks, including zero and 1-59 follow-ups; tabulate censored
landmarks separately. Score full 60s as primary, report a sensitivity
on all with at least one subsequent attempt. Also restart the future
block in the next match, keeping the original prefix and predictions.
Report no-return and partial groups' initial performance. No zero scores
for missing outcomes. Compare middle vs death using separate phase-only
histories and 60/60 windows, not the future phase mix of pooled players.

For each league, threshold, phase scope and landmark calendar year fit
only full blocks with the last target match ended before Jan 1. No tuning.
Zero is the phase baseline. Role ridge (standardized, alpha 10) uses
past phase shares, innings mix, log match count, log days elapsed and
average over. Fit past and future rates on these same covariates. Add to
the future role estimate the past deviation from expected role performance
times 1 (raw), n/(100+n) (fixed), or the prior completed blocks' residual
regression slope clipped to [0,1] (learned). With <10 prior blocks, use
zero role estimates and fixed shrinkage for learned. Report fallback use.
These weights are empirical predictive slopes, not latent variance ratios.

Primary: learned minus role and fixed in charged-run MSE at **60**.
Require both paired upper 95% endpoints negative and negative next-match
points. Equal player-league weight; resample whole registry IDs across
leagues together, 10,000 draws seed 42. Report league splits, season
omissions, calibration, correlations, other thresholds and wicket results
as descriptive only. Do not pool overlapping thresholds, pick a new
threshold from the results or infer performance for unobserved careers.
