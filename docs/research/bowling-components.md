# Do outcome components of 60 attempts forecast later matches?

Freeze before scoring. One question: after a bowler's first 60 recorded
attempts in a league, do separately weighted outcome components forecast
later-match deliveries better than a runs-and-wickets summary or one
common weight? Retrospective development evidence, not a holdout.

Known already: IPL season-to-season boundary suppression repeats more
than wickets ([persistence](player-persistence.md)), and moment-based
component shrinkage slightly **lost** to fixed shrinkage on IPL deliveries
([component study](component-ability.md), +.000155 nats). New here: thin
histories, five leagues, weights learned from earlier completed blocks.
The [first-N study](bowling-repeatability.md) has been seen; its cohorts
and aggregate results motivated this test.

**Classes.** Every non-super attempt gets exactly one, in this priority:
illegal (wide/no-ball), credited wicket, then by charged runs: dot (byes
and leg byes included), one, four, six (off-bat boundaries), other (2, 3,
5, all-run fours). Dot means no charged run, not no team run.

**Norms.** Per league and phase, class rates from matches completed before
the match's start day, 730-day half-life, 100 prior attempts from the
league's pooled rates, themselves with 100 prior attempts at .04/.05/.34/
.38/.10/.05/.04 (order above, other last). Norms for forecasts are frozen
at the landmark match start; no later update, including for later dates.

**Landmarks and targets.** First N attempts per registry ID and league,
N = 60 primary (30/120/240/480 descriptive, never pooled). The origin is
the landmark match's start day. Target: the next up to 60 attempts from
matches starting strictly after the landmark match's last day (same-day
matches excluded) and ending within 365 days of the origin. Discard the
rest of the landmark match. A target is final when origin + 365 days has
passed, even if 60 were reached sooner; the same rule gates training and
evaluation. Evaluate origins from 2018 whose window ends on or before the
league's last archived match date. Targets of 1-60 attempts enter both
training and scoring with one unit of weight per attempt; zero-attempt
targets carry no likelihood and are counted. Tabulate open windows too.
Estimand: mean loss per delivery actually bowled in later matches by
bowlers who returned, not a per-bowler average over everyone who reached
N. Also report equal-landmark weighting.

**Features.** From the prefix only. z(c) = log[(count(c) + 100 e(c)) /
(160 e(c))], e = mean pre-match norm over the prefix attempts (n + 100
in general). r, w = summed charged-run and wicket-class residuals over
(n + 100). value(c) = league mean charge per class on the same clock as
the norms, undecayed, 100 prior attempts at 1.2/0/0/1/4/6/2.1.

**Arms.** q(c | phase) proportional to norm(c, phase) exp(a(c) + s(c)):

- P: a = s = 0. Raw phase norm, descriptive.
- A: learned intercepts only (league drift, early-career cohort level).
- R: s = b1 r value(c) + b2 w [c = wicket]. Our operational two-number
  rating, not the best conceivable aggregate.
- F: s = z exactly. z already holds the 100 pseudo-attempts, so this is
  the existing n/(100+n) rule on counts, not a second shrinkage.
- S: s = g z(c). One common weight.
- C: s = (g + d(c)) z(c). Component weights partially pooled to common.

R/F/S/C all contain A's intercepts, so none can win by correcting drift.
Minimize over training attempts: sum(-log q) + sum(a^2)/(2 * .25) +
sum(d^2)/(2 * .25) + (g^2 or b1^2 + b2^2)/(2 * 100). Unscaled inputs, no
other constraints; the ridge terms make the optimum unique. No tuning.
Weights pool all leagues' training targets (norms and histories stay
within league); league-only weights are a sensitivity. An origin in year
Y uses only the fit of January 1, Y, on targets final strictly before it.

**Primary.** Attempt-weighted mean log loss at N = 60. Advance only if
C-A, C-R and C-S **all** have paired 95% upper endpoints below zero, stay
negative omitting any origin year, and are negative on two checks:
complete 60s only, and unknown phase, where every attempt is scored with
sum over phases of (prefix phase share) q(c | phase). The primary is told
the phase of each future attempt; the second check is not. Bootstrap:
10,000 multinomial draws of whole registry IDs across leagues, seed 42,
statistic = summed loss difference / summed attempts. Intervals condition
on the annual fits and ignore shared matches and opponents. A pass means
better prediction than these arms, not proof that components have
different underlying persistence.

**Controls.** (1) Fixed-fit alignment: hold each year's C fit; replace a
landmark's z by that of every other evaluated landmark in its league and
origin year in turn, and average the losses exactly (no sampling; own z
only if alone). Report donor minus A and donor minus C, no pass rule.
(2) Truncate the real archives at each fit date and at landmark
dates: weights and forecasts must be identical. (3) Synthetic recovery
of unequal planted weights and of a null.

**Secondary, descriptive.** Class-run CRPS, block mean charged-run MSE,
league splits, other N, fitted weights. For complete targets at 60: each
class's raw residual rate (indicator minus the norm of its own match and
phase, averaged over the block) in prefix and target, centered on league
means. Report correlation and lagged covariance with player-bootstrap
intervals beside binomial sampling variance p(1-p)/60. This is
descriptive: role, opposition and survival also produce covariance.
No winner model, tactical default or live ledger change on any result.

## Decision: gate failed on the common-weight contrast; no adoption

Protocol `3e7bd4f`, original text above unchanged. Component weights beat
intercepts and the runs-and-wickets summary, but not one common weight:
the C-S paired interval includes zero, so the advancement gate failed at
its first requirement. Keep existing ratings; no model or scoring change.

**Population.** At N = 60: 744 scored landmarks over 627 registry IDs,
34,978 target attempts, origins 2018-25. Of 890 evaluated landmarks 146
had zero, 314 partial and 430 complete follow-ups; 193 windows still
open. Evaluated by league: IPL 131, BBL 118, CPL 98, PSL 115, SMAT 428.

**Primary attempt-weighted log loss, all arms.** P 1.53166, A 1.53146,
R 1.53088, F 1.53245, S 1.52960, C 1.52916. Fitting z exactly (F) is
worse than the raw norm; both shrunken z arms (S, C) lead.

**Primary paired intervals (nats per attempt, player bootstrap).**

| Contrast | Mean [95%] |
| --- | ---: |
| C-A | -.00230 [-.00319,-.00145] |
| C-R | -.00172 [-.00259,-.00088] |
| C-S | -.00043 [-.00095,+.00006] |

**Gate failure: C-S upper endpoint +.00006 is not below zero.** For
context, C-F -.00329 [-.00442,-.00219], C-P -.00250 [-.00336,-.00163],
S-A -.00187 [-.00248,-.00125].

**Sensitivities.** Every other gate check was negative, so the interval
is the only failure: all eight omit-year points negative for C-A
(-.00204 to -.00256), C-R (-.00142 to -.00190) and C-S (-.00031 to
-.00059); complete-60 only (430 landmarks, 25,800 attempts) C-A -.00230,
C-R -.00174, C-S -.00049; unknown phase C-A -.00247, C-R -.00185,
C-S -.00049; equal-landmark weighting nearly identical (C-S -.00043).
League-only fits do not reproduce the pooled pattern: only BBL keeps all
three upper endpoints negative (C-S -.00147 [-.00284,-.00013]); IPL
C-S +.00003 [-.00118,+.00124] and SMAT C-S +.00007 cross zero, CPL
intervals cross zero, and PSL is positive on all three means.

**Donor control.** Replacing a landmark's z with each same-league,
same-year donor's z under the held C fit cost +.00203 nats per attempt
versus A and +.00433 versus C: the z vector is aligned with later
outcomes under the held fit. This does not prove individual skill, and
it does not establish that component and common weightings are
equivalent.

**Class residual correlations, complete 60s** (prefix vs target,
league-centered, player bootstrap; covariance beside binomial sampling
variance p(1-p)/60):

| Class | r [95%] | Covariance | Binomial var |
| --- | ---: | ---: | ---: |
| illegal | .221 [.119,.325] | .000212 | .000575 |
| wicket | .009 [-.082,.099] | .000008 | .000789 |
| dot | .284 [.198,.368] | .001667 | .003659 |
| one | .235 [.134,.335] | .001444 | .003897 |
| four | .159 [.069,.246] | .000344 | .001584 |
| six | .070 [-.028,.168] | .000065 | .000751 |
| other | .093 [-.004,.192] | .000099 | .000975 |

Dot, one, four and illegal repeat; wicket repeatability remains
unresolved, consistent with the first-N study. Descriptive only: role,
opposition and survival also produce covariance.

**Other thresholds and leagues, briefly.** At descriptive thresholds,
the unadjusted C-S intervals are below zero at 30 (-.00036
[-.00062,-.00010], 891 landmarks), 120 (-.00080 [-.00129,-.00031], 618)
and 240 (-.00061 [-.00104,-.00018], 467), while at 480 the estimate is
+.00002 [-.00056,+.00060] (270); C-A and C-R keep negative upper
endpoints at every threshold. These are different populations with
unadjusted intervals, descriptive only — no threshold was picked from
them. Under the pooled fits, C-S is negative in BBL (-.00141), CPL
(-.00109), IPL (-.00035) and SMAT (-.00025) but positive in PSL
(+.00053, which is positive on C-A and C-R too).

**CRPS and mean runs.** Class-value CRPS (attempt-weighted) does not
rank all arms like log loss — F beats R — and barely separates the
shrunken pair: P .77172, A .77139, R .77077, F .77071, S .77047,
C .77045. On squared error of predicted minus actual mean charged runs
per block, C does not beat S:
attempt-weighted .09073 versus .09068, equal-landmark .13746 versus
.13721 (F lowest equal-weighted at .13670). The scalar run target shows
the same absence of a component advantage as the gate.

**Clarifications.** The annual fit is indexed by the origin date: a
landmark is scored with the fit of January 1 of its landmark match's
start year, trained on targets final strictly before that day, however
late in the year the attempts fall. The prefix is known only after the
Nth attempt is bowled inside the landmark match — z, r and w are not
available at that match's start — and no remainder of the landmark match
is ever scored. The primary is phase-conditional: each target attempt is
scored at its true phase as if the future phase sequence were known in
advance; the unknown-phase check, scored on the prefix-share mixture, is
the one not told the phase.

**Limitations and reproduction.** Retrospective development evidence on
reused archives; not a holdout and no prospective validation. Intervals
condition on the annual fits, resample whole registry IDs, and ignore
shared matches, opponents and eras. A pass would have meant better
prediction than these arms, not proof of differing component
persistence; even that predictive bar was not met. Run
`python bowling_components.py` with the five local archives to write
`bowling-components.json` (per-N pooled summaries, league-only-60
sensitivity, covariance table, archive sha256 digests);
`python bowling_components.py --audit` re-checks that truncating or
mutating post-fit data leaves weights and forecasts bit-identical.
`test_bowling_components` runs in the offline CI list.
