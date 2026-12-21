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
