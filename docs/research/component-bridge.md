# Does external pre-debut bowling style predict IPL outcomes?

Freeze before scoring. One question: for a first-time IPL bowler, does the
seven-class outcome style of completed BBL/CPL/PSL/SMAT bowling predict
debut-year IPL outcome classes beyond experience, phase mix and aggregate
run/wicket form? This is a predictive bridge test, not a league-strength
ranking, causal estimate or deployment change.

**Cohort and target.** As in the [league bridge](league-bridge.md), identify
each registry ID's first recorded non-super IPL bowling day in either innings.
Score first days in 2018-26. For the fit used in debut year Y and frozen as of
January 1, Y, train only on covered IDs whose first IPL bowling day is in an
earlier archived year, including pre-2018 entrants exactly as in the league
bridge; no same-year or later debutant contributes. The target is the
chronological first up to 60 non-super IPL attempts on or after the debut day,
taking only matches whose final day is within that debut calendar year. A match
ending after December 31 contributes no attempts. Include 1-59-attempt and
otherwise short careers; never condition on returning, surviving or completing
60. One row per bowler.

Covered means at least one usable pre-debut external attempt. Only covered
bowlers enter training or scoring. Tabulate uncovered bowlers by debut year and
audit why no qualifying pre-debut attempt exists in each external archive; this
diagnostic is not a feature, and missing external evidence is not zero style,
zero form or zero experience. Do not score a year until the archive is complete
through the last IPL match ending in that year.

**Frozen inputs.** Use the seven classes, priority order, charged runs and
three phases exactly as in the [component study](bowling-components.md):
illegal (wide/no-ball), credited wicket, then dot, one, four, six or other by
charged runs; phases are the existing over-index bands 0-5, 6-14 and 15-19.
For each external non-super attempt, use its own source league's pre-match-day
phase norm and class charge value; only source matches ending before that
match's start day enter either clock. Use the component-study constants:
a 730-day half-life for class counts, 100 prior attempts, pooled class-rate
prior .04/.05/.34/.38/.10/.05/.04 and undecayed charge-value prior
1.2/0/0/1/4/6/2.1 in the class order above. Only external matches whose final
day is strictly before the debut day may contribute. Same-day external matches
are excluded.

Pool all usable external attempts across BBL, CPL, PSL and SMAT for bowler i.
Let n be their total, count(c) their class counts, and e(c) the mean of the
attempt-specific external norms for class c. With fixed 100 pseudocounts,

- z(c) = log[(count(c) + 100 e(c)) / ((n + 100) e(c))],
- r = sum_t[runs(t) - sum_c norm(t,c) value(t,c)] / (n + 100),
- w = sum_t[1(class(t) = wicket) - norm(t,wicket)] / (n + 100),
  with both sums over the pooled external attempts t.

Use the league-bridge X unchanged: in fixed source order BBL/CPL/PSL/SMAT,
log1p(source attempts)/5, followed by aggregate external phase counts divided
by 30 + n. Thus X has four experience and three zero-prior phase-share columns.

Separately compute IPL phase norms N(i) and class charge values v(i) from IPL
matches whose final day is strictly before the debut day, using the same
norm/value clock. Freeze both at the debut day and use them for every target
attempt, however late in the season it occurs.

**Arms.** For class c in target phase p,

q(c | p) proportional to N(i)[p,c] exp(a(c) + beta(c).X(i) + tilt(i,c)),

with the softmax over c taken separately within each phase. Here beta(c) is a
length-seven vector, so every experience/phase-share column has a
class-specific coefficient. A is the raw IPL phase norm: a = beta = tilt = 0.
B fits intercepts a and X coefficients beta with tilt = 0. Each later arm keeps
all of B and changes only tilt:

- C: tilt(c) = b1 r v(i)[c] + b2 w 1[c = wicket].
- D: tilt(c) = g z(c).
- E: tilt(c) = (g + d(c)) z(c).

No arm combines the r,w tilt with z. The shared B terms in C/D/E are
re-estimated jointly with each arm's tilt, not fixed at B's fitted values.
Inputs are unscaled and there are no sum-to-zero or other constraints. Penalize
active parameters exactly by
sum a^2/(2*.25) + sum beta^2/(2*.25) + sum d^2/(2*.25) +
(b1^2 + b2^2 + g^2)/(2*100), omitting terms absent from the arm. Every beta
element, including phase-share coefficients, uses the .25 experience variance.
The positive ridge terms make each optimum unique.

**Annual fit and loss.** Fit all arms independently once per debut year, with
no tuning, validation set, coefficient constraints or year-specific exceptions.
The training likelihood gives every covered player total weight one regardless
of target length. Write L(i) for player i's mean per-attempt negative log q
over that player's k target attempts and R for the ridge penalty above.
Minimize sum_train L(i) + R. Thus every training player has total likelihood
weight one; do not weight by k or otherwise rescale the penalty by attempts or
cohort size. Testing uses the same player-level mean per-attempt log loss,
then averages those means equally over covered players.
The primary is phase-conditional: each target attempt is scored at its actual
phase, as if the future phase sequence were known.

**Primary gate.** For each player form the paired mean-loss differences D-B
and D-C. Resample whole registry IDs multinomially with replacement within each
debut-year stratum, preserving the original stratum sizes, pool the resampled
rows in their original year proportions, and repeat 10,000 times with seed 42.
The statistic is the equally weighted mean of resampled player differences.
Advance only if both upper endpoints of the paired two-sided percentile 95%
intervals are below zero and both unresampled point differences remain negative
after dropping 2026 rows without refitting. Report annual training/test
support, coverage, losses and fitted coefficients, but do not use those
diagnostics to select or tune a model.

**Secondary, descriptive only.** For the unknown-phase check, replace the
phase-conditioned distribution for every target attempt by the fixed mixture
sum_p pi(p) q(c | p), where pi(p) = (external phase count(p) + 10)/(n + 30):
30 uniform pseudocounts total, not the zero-prior X shares. For the scalar
check in every arm, average each attempt's phase-conditional expected charge
under q and frozen IPL values v(i), square the error against the player's
actual mean charged runs, and report equal-player MSE; repeat it under the
unknown-phase mixture. Fit and score E in the same tables, but give it no
advancement gate.

For the donor control, hold each year's D fit and replace each covered test
player's z by the z of every other covered player debuting in the same year in
turn, exactly rather than by sampling. Keep that player's X, IPL norms/values
and target fixed; if the year has only one covered player, use the player's own
z. Average donor losses exactly within each player before the equal-player
mean. Report donor-minus-B and donor-minus-own-D mean log-loss differences
descriptively. Also report support, losses and the primary contrasts for the
overlapping subset with n(SMAT) > 0. Neither secondary result changes the gate.

**Archive audit.** Before any result counts, verify on the real archives, not
only synthetic data, that truncating every archive at each January 1 annual fit
date leaves that year's training rows and fitted coefficients bit-identical;
and that truncating the external and IPL archives at each debut day leaves that
player's frozen inputs and pre-debut prediction bit-identical. Matches ending
on a cutoff day are not available at that cutoff. Deleting or mutating records
after the relevant cutoff must have no effect on the corresponding fit, frozen
input or pre-debut prediction. Target outcomes are evaluation labels only and
may never enter features or fits.

**Limitations.** This is retrospective evidence on selected IPL entrants, not a
prospective holdout. Selection, registry-linkage errors, opposition, role,
team quality and survival can all produce predictive signal without portable
bowling ability. The four external competitions are pooled in z/r/w except for
the coarse X columns, so this is not a source-league strength ranking.
Uncovered players are outside the estimand. Short targets are noisy but receive
the same player weight by design. The phase-conditional primary uses the future
phase sequence and is not a live forecast; the unknown-phase mixture is only a
secondary approximation. Intervals condition on the annual fits, resample only
within debut year, and ignore shared opponents, venues, matches and eras. The
archives and players overlap the prior league and component studies, so this is
not an independent replication. A pass would establish out-of-sample predictive
transfer under this protocol, not a causal effect or a rating-system change.

## Decision: FAIL; retain the existing controls

Protocol `5871d19`, clarified in `17875df`. External pre-debut outcome
style did not meet the primary gate: D-B was negative on average but its
paired interval crossed zero. D-C was negative with a negative upper
endpoint, while E was descriptive only. No arm is promoted; there is no
rating or deployment change.

### Results

The 2018-26 cohort had 220 first recorded IPL bowlers; 136 were covered
and contributed 5,784 debut-year target attempts. Seventy-two covered
players had fewer than 60 attempts but count equally. Source coverage was
BBL/CPL/PSL/SMAT 30/24/18/81, with overlap allowed. Uncovered players are
outside the estimand, not zero external evidence.

Phase-conditional equal-player mean log losses were:

| Arm | Loss |
| --- | ---: |
| A raw IPL phase norm | 1.609734 |
| B experience/phase shares | 1.602284 |
| C plus external r,w | 1.603124 |
| D plus shared z style | 1.599310 |
| E plus class-specific z style | 1.599139 |

Paired contrasts were D-B -.002974 [-.006410,+.000768] and D-C -.003814
[-.006402,-.001269]. Without 2026 rows, without refitting, they were
-.003648 and -.004653. Because D-B's upper endpoint was positive, the
primary gate failed and D-B remains unresolved. E's lower loss cannot be
selected after the fact and had no advancement gate.

Unknown-phase descriptive point differences were D-B -.003540 and D-C
-.004476. Known-phase equal-player MSEs against actual mean charged runs
were A-E .367206/.320225/.326176/.319165/.318642; E was lowest, but this
scalar check was descriptive. The donor control cost +.003307 versus B
and +.006281 versus own-player D, supporting alignment of z with outcomes
under the held fit without proving portable individual ability.

Among overlapping players with any SMAT attempts, 81 players supplied
3,271 attempts; D-B was -.001803 and D-C -.004087. This is not a
SMAT-only contrast because pooled external inputs can include other
sources and coverage is selective.

### Audit, limitations and reproduction

`--audit` replay passed 576 old cohort/coverage checks, 680 debut-day
prediction checks, 45 annual-fit checks and mutation refits. Post-cutoff
truncation or mutation left fits, frozen inputs and predictions
bit-identical; targets remained evaluation labels only.

Evidence remains retrospective on selected IPL entrants using reused
archives. Selection, linkage errors, role, opposition, team quality and
survival can create apparent transfer. The phase-conditional primary knows
the future phase sequence; the unknown-phase mixture is approximate.
Intervals condition on annual fits, resample within debut years, and ignore
shared opponents, venues, matches and eras. Overlapping source archives
prevent source-league or causal interpretation.

Reproduce from the repository root with `python component_bridge.py --audit`,
then `python component_bridge.py` using the local archives to write
`component-bridge.json`. `test_component_bridge` runs offline in CI.
