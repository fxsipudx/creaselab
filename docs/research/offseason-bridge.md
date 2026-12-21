# Does new offseason external style improve on established IPL history?

Freeze before scoring. For a bowler who already has IPL experience, does
seven-class outcome style from the most recent BBL/CPL/PSL/SMAT offseason
predict the next IPL season beyond that bowler's established IPL history?
This is a predictive bridge test, not a causal effect, a league-strength
ranking, or a deployment change.

## Cohort, windows and targets

Use one row per registry ID and IPL calendar season Y in 2009-2026 for
every ID with at least one non-super IPL bowling attempt in IPL season
Y-1. Returning in year Y is not required. Reject overlapping archives,
any cross-year IPL match, missing registry IDs and ambiguous overlapping
match order for a player.

The forecast time is immediately before the first archived IPL match
start day in calendar year Y, the opener. It is not the player's first
return day. The previous IPL last end day is the final archived IPL end
day in season Y-1. External evidence uses only BBL/CPL/PSL/SMAT matches
whose start day is strictly after that previous IPL end day and whose
final day is strictly before the opener. Same-boundary matches are
excluded. No other external competition is used.

IPL history is every IPL attempt ending strictly before the opener. IPL
phase norms and class charge values are frozen from completed IPL matches
ending strictly before the opener, using the component-study NormClock.
External attempts use their own source league's pre-match-day norms and
values under the same clock rules. Classes, charged runs, phases, priors,
100 pseudocounts and the 730-day half-life are exactly those of the
component study.

The label is the chronological first up to 60 non-super IPL attempts in
calendar season Y. Retain 1-59-attempt targets and zero-target
nonreturners. Never use future selection, survival or completion as a
feature. Tabulate every eligible player-year by external coverage and by
0, 1-59 or 60 target attempts, with player IDs. Performance scoring is
restricted to covered returners: rows with any qualifying external
attempt and at least one target attempt. Missing external evidence is not
zero style, form or experience.

## Features and arms

For class c and phase p,

q(c|p) proportional to N[p,c] exp(a(c) + u.beta(c) + tilt(c)),

where N is the frozen IPL phase norm and the softmax is within phase.
Let n be cumulative pre-opener IPL attempts. The IPL history vector u is
log1p(n)/5 followed by cumulative IPL phase counts/(n+30); every element
has a class-specific coefficient. Let z_IPL be the component-style
seven-class cumulative IPL log ratio using attempt-specific IPL norms.

External X is unchanged from the component bridge: fixed-order
BBL/CPL/PSL/SMAT log1p(attempts)/5 and aggregate external phase
counts/(30+n_external), with class-specific coefficients. External z, r
and w are the pooled component-study style, charged-run residual and
wicket residual over qualifying offseason attempts only.

Arms are nested except for the D/E alternative tilts:

- A: frozen IPL norm plus intercepts and class-specific u.
- B: A plus shared g z_IPL.
- C: B plus class-specific external X.
- D: C plus b1 r v(c) + b2 w 1(c=wicket), where v is the frozen IPL
  charge-value vector.
- E: C, not D, plus shared h z_external.

Fit each forecast year independently on covered returners from earlier
completed seasons only. Test seasons are 2018-2026. No tuning or model
selection. Active intercepts and all X/history coefficients have ridge
variance .25; shared slopes g, b1, b2 and h have variance 100. The
objective is the sum of per-player-season mean log losses plus the ridge
penalty, so every training player-season has total likelihood weight one
regardless of target length.

## Scoring and gate

The primary metric is the equal-player-season mean of each row's mean
per-attempt negative log q, conditional on each target attempt's actual
phase. Form paired differences E-B and E-C. Resample whole registry IDs
across seasons with replacement using 10,000 multinomial draws, seed 42;
because IDs can contribute multiple player-seasons, each bootstrap
statistic is the resampled sum of row differences divided by the
resampled number of rows. Advance only if both paired percentile 95%
upper endpoints are below zero and both unresampled point differences
remain negative after dropping 2026 rows without refitting.

Descriptive only: E-D; annual support and fitted slopes; unknown-phase
loss using the player's previous-IPL-season phase counts plus 10
pseudocounts per phase; squared error of predicted mean charged runs
against the actual target mean under frozen IPL values; the 2024-26
subset; and two controls. The donor control holds the annual E fit and
replaces only external z by the z of every other covered returner in the
same year in turn, averaging exactly within player before comparing
donor loss with B, C and own E. The matched stale control replaces only
external z with the same player's prior-offseason z where available,
recomputed in the previous global offseason window even if the player was
not an eligible row that year. Report matched own-E versus stale support
and delta. Neither control is
causal evidence: the donor control breaks identity alignment, while the
stale control mixes freshness, amount of evidence, era and selection.

## Audit and output

Before scoring, `--audit` must use deterministic sorting and strict
end-before-opener truncation of the raw archives. For every test year,
drop current/future seasons, rebuild that year's annual fit and compare
it bit-for-bit with the full-archive fit. Rebuild all eligible rows at
the opener, including zero-target nonreturners, and compare frozen inputs
and predictions bit-for-bit. A/B predictions are defined for every
eligible row; external-arm predictions are defined only for covered rows.
Mutating target classes, phases or runs must not change any prediction.
Print check counts. Input archive hashes and all report values are written
to `offseason-bridge.json` with `allow_nan=False`.

Limitations include retrospective reuse of archives, selective external
coverage, registry-linkage errors, role and opposition differences,
team quality, survival selection and shared opponents/venues/eras. The
phase-conditional primary knows the future phase sequence; the
unknown-phase result is only descriptive. Bootstrap intervals condition
on the annual fits and do not capture all shared-match dependence.

## Results

Protocol `5308dc8`, clarified by `af1e035`.

### Coverage

For 2018-26 there were 1040 eligible player-seasons: 496 externally
covered and 544 uncovered. Target counts for 0/1-59/60 attempts were
155/105/236 covered and 194/89/261 uncovered. Scoring used 341 covered
returner rows from 141 registry IDs and 16964 target attempts.

### Primary gate

Equal-player-season phase-conditional losses for A/B/C/D/E were
1.565628/1.560321/1.560633/1.560760/1.560406. E-B was +.000085
[-.000871,+.001066] and E-C was -.000227 [-.001062,+.000645]. After
dropping 2026 rows without refitting, E-B was +.000132 and E-C was
-.000195. The gate fails; retain IPL-only history.

### Descriptive results

E-D was -.000354 [-.001057,+.000350]. Unknown-phase differences were
E-B -.000061 and E-C -.000347. Actual charged mean run MSE was .135844
for B and .137364 for E.

Donor-control differences were donor-B +.001632, donor-C +.001320 and
donor-E +.001547. In the matched stale control, same-player older minus
latest was -.000221 over 226 rows and 100 IDs. These controls demonstrate
neither freshness value nor causal inference.

For 2024-26 there were 79 scored rows, with E-B +.000272 and E-C
+.000205. Scored rows in 2024/2025/2026 were 47/26/6; eligible rows
with SMAT were 47/17/0. Only 16 of 128 eligible 2026 rows were
externally covered; missing coverage may reflect archive gaps and
cannot establish inactivity.

### Audit and reproduction

Replay `--audit` passed 45 fits; 1040 inputs, including 349 zero-target
rows; 3568 prediction checks; and 3568 label-mutation checks. Reproduce
with `.venv/bin/python offseason_bridge.py --audit`, then
`.venv/bin/python offseason_bridge.py`, which writes local
`offseason-bridge.json`.
