# Is the one-over generative continuation consistent with the direct chase curve?

Research protocol only; no result has been scored here. The question is
narrow: at the start of over 15 in a standard IPL chase, does propagating
the existing dynamic delivery law through that over reproduce the direct
scoreboard-v2 first-team win probability closely enough to treat the two
model layers as generatively consistent?

## Estimand and information set

Use supported, unadjusted, regulation IPL chases from held-out seasons
2018-26 with exactly 14 completed overs and an active chase. The first
delivery bowler of over 15 is the announced-starter proxy. That identity
is the only current-over input. Opening strike is inferred only from the
final delivery of over 14; unknown strike is mixed equally. No current-over
recorded striker, outcome, following over, future replacement or future
bowler enters the forecast.

The direct estimate is scoreboard v2's first-team probability at legal
ball 84 (`p84`). The continuation estimate propagates over 15 with
`over_kernel.propagate`, evaluates scoreboard v2 at legal ball 90 on
branches where the chase remains active, and averages those `p90` values
under the generated branch probabilities. In a fully coherent joint model
the continuation mean would martingale back to `p84`; here the two models
are separately fitted, so equality is a diagnostic rather than a required
identity.

## Frozen components

Build the delivery panel once with `over_scenarios.panel` and
`DistributionHistory`, preserving the strict completed-day release clock.
For each held-out year, fit the seven-class delivery model only on panel
rows whose match end date is in an earlier calendar year. Use
`over_dependence.attempts` for those training rows alone, refit the six
within-over state covariates, and split the estimator with
`dynamic_over.compile_law`. Never call `attempts` on held-out overs: their
observed delivery sequences are labels and integrity checks only. Recurse
with the existing event kernel, neutral replacements, free-hit rule,
six-illegal cap, starter actor profile and original opening-strike proxy.
Retain the same 60-attempt bowler/batter support rule as the over panel.

Fit scoreboard v2 through `scoreboard_v2.history` and `fit` once per year,
using strict prior calendar years. Evaluate both branch and direct states
through `scoreboard_v2.features`. Cache those annual fits. Separately
compute the rolling par for each fixture day from the last 100 eligible
first totals completed strictly before that day, defaulting to 160; fitted
coefficients and the resource table do not update within a year.

## Terminal and ambiguous branches

Branches reaching the target are settled for the defending first team at
probability 0. Branches all out short of the tie are settled at 1. A
branch all out exactly on the tie has no cricket continuation in this
one-over kernel: assign it an unknown probability in the closed interval
[0,1]. Report that mass separately and carry the interval through the
continuation mean. A neutral tie value of .5 is reported only as an
explicit sensitivity; unknown mass is never silently dropped or
renormalized. Kernel mass omitted beyond the six-illegal cap is also
reported. Retained branch probabilities are explicitly conditional on not
exceeding that cap, matching the parent dynamic-over study.

Rows ending the chase during over 15 are included. There is no requirement
that over 16 exist. Rows with nonstandard or inconsistent targets, over
numbering or legal-ball miscounts, panel/state mismatches, an unknown pair
after a wicket at the end of over 14, or insufficient participant support
are excluded and counted by reason. Actual settlement uses the same
first-team winner label as scoreboard v2; unsettled rows can still enter
the descriptive consistency means but not either win Brier.

## Report, if run

For each year and pooled across years, report support, terminal rows,
mean continuation-minus-direct difference and mean absolute difference,
direct and continuation settlement-win Brier scores, actual minus expected
over-15 runs, tie mass, kernel overflow and scoreboard/branch mass checks.
Report the tie interval and the neutral-.5 sensitivity rather than a single
hidden tie convention. These are descriptive equal-row summaries, not a
promotion gate, causal estimate or betting score.

`python continuation_check.py --audit` performs structural checks without
scoring. In the latest available over-15 example, mutating current-over
outcomes, batters and relief bowling while preserving the first delivery
bowler must leave all prefix and propagation inputs unchanged. The audit
also reports that every delivery-training row ends in a strictly earlier
year than its held-out fold.

## Limits

The starter proxy is not a timestamped announcement and contains more
information than a pre-over scoreboard alone. Therefore a continuation
mismatch is an information mismatch as much as evidence of mathematical
incoherence; agreement would not prove coherence either. Scoreboard v2 is
an independently fitted reduced-form curve, the kernel uses approximate
strike/end changes and neutral replacements, and the scoreboard does not
model super overs. Repeated retrospective reuse of 2018-26 remains a
development-sample limitation. This diagnostic has no promotion,
deployment or action-ranking consequence.

## Results — Stage D

Run record, not rerun for this note:
`.venv/bin/python continuation_check.py --audit` completed first, then
`.venv/bin/python continuation_check.py > continuation-check.json` wrote
the result artifact.

The audit reported all 394 prefix-mutation checks passing across nine
strict annual folds. The scored panel contained 394 over-15 chase rows,
including 2 terminal rows. Exclusions were 15 nonstandard, 24 inactive,
1 missing, 1 legal-ball miscount, 27 unknown pair and 145 unsupported.

First-team win means were .472725 direct and .471572 continuation. Mean
continuation-minus-direct difference was -.1153 percentage points; mean
absolute difference was .86405 percentage points. Settlement-win Brier
was .114310 direct and .113416 continuation.

Expected versus actual over-15 outcomes were 9.1599 versus 8.9518 runs
and .36487 versus .34518 wickets. Mean unresolved-tie mass was 1.13e-11.
The uncertainty band is solely the protocol's unresolved-tie interval,
not a confidence interval. Maximum kernel overflow was .00076353 and
maximum mass error was 6.7e-16.

These are descriptive equal-row results, not inference. The direct and
continuation estimates use different information, so the difference does
not by itself establish either coherence or incoherence.
