# Is the next scoreboard revision predictable out of year?

Pre-scoring protocol for one compact diagnostic. This is not a new winner
model, not a ledger change and not grounds for adoption. Earlier exploratory
chase10 binned output was seen during development only; it is not evidence
and must not select features, years, contrasts or the pass rule here.

## Frozen panel and transitions

Use `scoreboard.py` exactly as frozen v1 on the local IPL archive. Do not
modify v1 or refit its winner probabilities. The replay must equal the full
saved `scoreboard-results/ipl/predictions.json` rows exactly, including
match id, year, first batting side, state, outcome label, adjustment flag,
training cutoff and probability; comparing probabilities alone is not
parity. The recomputed headline must be 601 decided matches and
match-weighted log loss .543723945. Probabilities always refer to the side
batting first.

Reconcile the rows against the raw archive before making transitions. Overs
must be sequential, and every replayed state must agree with independently
counted score, wickets and legal balls. The legal clock remains v1's count
of non-wide and non-no-ball deliveries. An over with more than six legal
balls, or fewer than six before the final recorded over, is an error unless
the innings-level `miscounted_overs` declares that same zero-based over
number and its exact legal-ball count. A declared final over must also match
exactly; a naturally short final recorded over remains permissible because
the innings may have ended. An unmatched or mismatched declaration is an
error, as is any undeclared irregularity. Add the signed differences from
six for accepted declarations when determining legal-ball exhaustion at
innings end: one seven-ball declaration permits 121 legal balls in a full
20-over innings, while one five-ball declaration permits 119. This adjusted
endpoint is validation only: never rewrite the v1 legal clock or its frozen
`limit` and checkpoint logic. Report the number of accepted declarations as
`declared_miscounted_overs`. A method-adjusted chase may be incomplete before
its adjusted target; the nominal v1 target is nonterminal for scan validation,
but the entire game remains excluded from transitions.

A missing first-innings checkpoint is explained only when the recorded
innings ended before that legal-ball count. A missing chase checkpoint is
explained when the chase ended before that count or was already settled on
that count. Any other missing or extra checkpoint is an error, not silently
omitted support.

The seven origins are first6, first10, first15, break, chase6, chase10 and
chase15. Only a reached checkpoint creates an origin. Its target is the next
reached checkpoint in that order. If the first innings ends before the next
first-innings checkpoint, jump directly to break. If the chase ends before
the next chase checkpoint, or after chase15, the target is the official
settled label `y` (1 for a first batting win, otherwise 0). For a terminal
target the regression label is `y - p_now`; otherwise it is
`p_next - p_now`. Exclude entire method-adjusted games and games with no
settled first batting label (void, abandoned or unresolved). Report these
counts, checkpoint explanations, transition support, terminal settlements
and observed signed and absolute drift for all years 2018-26.

## Out-of-year fits

Years 2018-19 are warmup only. For each test year 2020-26 fit using only
previous completed calendar years; no same-year or future match influences a
fit. Fit a separate standardized ridge regression with alpha 100 for each
origin. There is no tuning, sample reweighting, probability calibration or
winner-model selection. The zero-revision baseline predicts a revision of
zero.

Primary score: augmented minus zero revision mean squared error, pooled over
origins except chase15 (whose target is always the direct result). Average
reached transitions within each match first, then matches equally. Use
10,000 paired whole-match bootstrap draws within year, seed 42. The primary
gate requires a negative upper 95% endpoint and a negative point difference
excluding 2026. State minus zero and augmented minus state are descriptive
contrasts with the same paired draws.

## Exact feature vectors

The state arm has eight raw inputs in this order:

1. `p_now` at the origin.
2. `logit(p_now)`, with `p_now` clipped only inside the logit to
   [1e-15, 1-1e-15].
3. scoreboard `score`.
4. scoreboard `wickets`.
5. legal balls left implied by the checkpoint and scoreboard `limit`.
6. scoreboard `target`, or zero in the first innings.
7. runs to TIE (not win), `target - 1 - score`, or zero in the first
   innings. The formula is unchanged.
8. required rate `(target - score) / balls_left`, or zero in the first
   innings.

The augmented arm appends these eight prefix inputs in this order:

1. `window_runs`: total delivery runs in the last 12 legal balls.
2. `window_wickets`: scoreboard-counted wickets in that window. Retired
   hurt and retired not out are not counted, matching v1.
3. `window_legal`: number of legal deliveries in the window, at most 12.
4. `pair_vacancies`: number of the two batting slots vacant after any
   Cricsheet wicket entry on the cutoff delivery, including a retirement
   (0, 1 or 2).
5. `pair_faced_low` and 6. `pair_faced_high`: the two current batters'
   prior balls faced in this innings, sorted so striker end cannot matter.
   A vacant slot contributes zero. Faced means the listed batter received a
   non-wide delivery; no-balls count. The cutoff delivery is included when
   faced, but the next ball is never inspected.
7. `bowler_top_overs`: legal balls bowled by the most-used bowler in this
   innings through the cutoff, divided by six.
8. `bowler_second_overs`: the same quantity for the second-most-used
   bowler, or zero if absent.

For the window, start immediately after the `(N-12)`th legal delivery when
`N` legal balls have occurred, otherwise at the innings start, and include
every wide or no-ball delivery through the cutoff. Thus intervening illegal
delivery runs and wickets count, while pre-innings and post-innings penalty
runs are not window events. Use only deliveries in the same match and before
or at the checkpoint. First-innings origins use the first innings; chase
origins use the chase; at break use the first innings only, even though the
target is already known. At a completed innings break the pair is the pair
recorded on the final first-innings delivery after removing players out on
that delivery. No next checkpoint, next ball, terminal target, future
eligibility, outcome, year or cross-match player history is a feature.

## Secondary reporting and audit

Secondary Brier scores compare the eventual settled `y` with
`clip(p_now + predicted_revision, 0, 1)`. This is descriptive only and does
not adopt the revised winner probability. Report the nonterminal pooled
origins separately from chase15 to result, plus per-origin support, target
mix, early settlements and drift.

The real `--audit` path must use the actual archive and saved panel. For
each origin, truncating the match immediately after the cutoff and mutating
a later delivery must leave forecast features exactly unchanged, while
mutating the cutoff delivery must change the prefix vector. Mutating target,
outcome or eligibility fields must not change features. For every test
year, poisoning same-year labels and features plus future-year rows must
leave that year's fitted predictions unchanged. The audit prints counts of
these checks and raises on failure.

The scoring run writes local `forecast-consistency.json` with
`allow_nan=False` under `threadpool_limits(1)`. It is a retrospective
diagnostic on reused seasons; even a pass only motivates a separately
pre-registered prospective test.

## Results — verified revision

Verified study snapshot: frozen at `a118b00`, with the miscount
clarification at `3cb9892`. Run record, not rerun for this note:
`.venv/bin/python forecast_consistency.py --audit` completed first, then
`.venv/bin/python forecast_consistency.py` wrote `forecast-consistency.json`.

The replay reproduced 4,171 saved predictions exactly. The frozen headline
remained 601 decided matches with match-weighted log loss .543723945. The
archive contained 607 matches; one had no origin checkpoint. Excluding seven
method-adjusted and five unresolved matches left 594 matches and 4,112
origins for transition analysis. One declared miscount was accepted: a
seven-ball over dated 2018-04-09. Across all years there were 8 early
settlements at chase6 and 27 at chase10.

The prefix truncation/mutation audit used one real case per origin and
passed. The annual prediction audit performed 6,610 checks with maximum
prediction change 0.

For the 2020-26 primary evaluation, support was 478 matches and 2,858
transitions. Mean squared revision error was .0234380055 for zero,
.0231772548 for state and .0233898652 for augmented.

The primary augmented-minus-zero difference was -.00004814, with paired
95% interval [-.00038562, +.00030197]. Excluding 2026, the point difference
was +.00010752, so the frozen gate is a FAIL. Descriptively, state minus
zero was -.00026075 with paired 95% interval [-.00052638, +.00001608], and
augmented minus state was +.00021261.

Reported secondary Brier scores for zero/state/augmented were
.19239415/.19290184/.19308104. No adoption follows from this diagnostic.
