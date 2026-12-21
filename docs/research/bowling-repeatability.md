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

## Decision: keep the fixed rule; no minimum-volume claim

Protocol `73ac674`. At 60 attempts the learned weight beat role alone,
but not fixed shrinkage. The simple phase norm had the lowest pooled
run RMSE at every threshold on full follow-ups. Neither a positive
correlation nor improvement over the role regression establishes a
forecasting advantage over the phase norm.

| First N | Eligible | Full next 60 | Run r | Wicket r | Phase | Role | Raw | Fixed | Learned |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 30 | 1,075 | 541 | .145 | .031 | .2652 | .2768 | .4097 | .2721 | .2758 |
| 60 | 890 | 467 | .232 | -.0001 | .2640 | .2746 | .3248 | .2668 | .2693 |
| 120 | 714 | 408 | .157 | -.013 | .2495 | .2659 | .3864 | .3079 | .2630 |
| 240 | 531 | 343 | .214 | .050 | .2699 | .2731 | .2859 | .2739 | .2708 |
| 480 | 290 | 214 | .209 | .045 | .2404 | .2533 | .2617 | .2564 | .2524 |

Last five columns: run RMSE per attempt. Correlations are unadjusted
Pearson correlations between past and future phase-relative block means,
not percentages of skill. Each row has a different population. At 240
and 480, respectively 79 and 52 full blocks used the small-sample
fallback. No fallback at 30/60/120. Do not choose the best-looking
threshold or interpret this as a monotone learning curve.

### Primary paired MSE

467 records from 402 unique players, landmark years 2018-25.

| Learned minus | Full [95%] | Next match start [95%] |
| --- | ---: | ---: |
| Role | -.00286 [-.00492,-.00088] | -.00306 [-.00482,-.00136] |
| Fixed | +.00137 [-.00187,+.00474] | +.00215 [-.00113,+.00543] |
| Phase (diagnostic) | +.00283 [-.00121,+.00689] | +.00005 [-.00376,+.00382] |

Omitting each evaluation year from the scores kept both primary signs
unchanged. The fitted run weight averaged .128, versus fixed .375;
this is the average of clipped, historical role-residual slopes, not
a recommended prior. Mean run prediction minus observation, in model
order: -.0253, -.0430, +.0217, -.0187, -.0356. For credited wickets,
RMSE was .03030/.03300/.04405/.03445/.03281. Very little marginal
wicket repeatability, not proof that wicket skill is absent.

### Opportunity selection

193 additional 60-attempt landmarks were too recent for 365 days of
archive follow-up. Of 890 eligible records, 20 had no further attempts,
403 had 1-59, and 467 had 60 or more. Initial charged-run residuals
averaged +.0866, +.0762 and +.0218 respectively. **146** had no recorded
bowling in a later match (+.0989 vs +.0379 for the 744 who did).
Finishing a spell is not receiving another match. This difference does
not identify why a player stopped bowling. Calendar coverage does not
guarantee complete fixture coverage or equal opportunities by league.

Including partial follow-up (870 records), run correlation fell to .161;
learned minus fixed MSE +.00397 [-.00085,+.00878]. On 430 records with
60 attempts available after the original match, r was .237 for the exact
next block vs .264 starting in a later match. Predictions were unchanged.
The positive run correlation is not confined to shared-match conditions.

### League and phase splits at 60

| League | Full / eligible | Run r | Phase RMSE | Fixed | Learned |
| --- | ---: | ---: | ---: | ---: | ---: |
| IPL | 88 / 131 | .154 | .2899 | .2848 | .2915 |
| BBL | 75 / 118 | .024 | .2333 | .2599 | .2554 |
| CPL | 62 / 98 | .366 | .2651 | .2560 | .2591 |
| PSL | 73 / 115 | .122 | .2768 | .2909 | .2955 |
| SMAT | 169 / 428 | .295 | .2566 | .2527 | .2548 |

Middle-only r=.146 (209/681 complete), death-only r=.133 (84/412).
Six middle and 32 death forecasts used fallback. Sparse and selected
subgroups do not establish differences in skill stability. Nor does
within-SMAT correlation validate an SMAT-to-IPL conversion.

Run `python bowling_repeatability.py` with the five local archives.
`bowling-repeatability.json` contains per-league and pooled summaries.
Metric columns are charged runs, credited wickets. Comparisons subtract
role and fixed from learned. `matched` and `next_match` use identical
records. Bootstrap intervals condition on the historical fits; clustering
by player does not capture all shared match or era effects. The archives
have been reused; no claim of prospective validation.
