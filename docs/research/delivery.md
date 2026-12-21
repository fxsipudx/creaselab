# Delivery sequences and shot control

[Research index](../../RESEARCH.md) | [Reproduction guide](../../REPRODUCE.md)

## Do predicted delivery characteristics help forecast scoring?

**No improvement from the live bowler update.** We tested six-category
delivery log loss on 67,291 attempts in 279 IPL matches, 2021-24. The
screen required E to beat B and D overall and when excluding each season's
scores in turn. Lower is better. Wicket and 4/6 columns are binary log
losses derived from the same probabilities. The latter tracks the existing
four or six-plus total-run classes, not necessarily a bat boundary;
wickets take priority over illegal deliveries and run classes.

| In-play model | Six categories | Wicket | 4/6 |
| --- | ---: | ---: | ---: |
| A: player and matchup histories, score and state | 1.381340 | .198168 | .462674 |
| B: A + last three outcomes and last-bowler flag | 1.377632 | .198394 | .460623 |
| C: B + unordered recent delivery tags | 1.378400 | .198872 | .460760 |
| D: B + predicted length, line and variation probabilities | 1.378587 | .198882 | .460576 |
| E: D + bowler-specific in-innings update | 1.379448 | .199056 | .460661 |
| E with update category names permuted per match | 1.380818 | .199082 | .461249 |

Type models fit earlier seasons starting in 2019, including for the
second-stage training rows. Their predictions use context and the last
three tags and outcomes, unordered. For each field, E adds
`(12 * predicted probability + prior category count) / (12 + prior tagged attempts)`
for this bowler in this innings. This is a heuristic, not an independent
Bayesian prior: some recent balls contribute to both terms. The outcome
model fits earlier seasons starting in 2020, using the delivery study's
regularization. All forecasts precede the current delivery. Availability
of prior tags in real time is not established.

E minus B was +0.001816 (paired season interval +0.000593 to +0.002871).
E minus D was +0.000860 (+0.000393 to +0.001272), worse every season.
These are descriptive percentiles over 256 ordered season resamples.
E beat the shuffled update, but not omitting the update. A synthetic
check imposed a strong relationship between the full-length probability
update and outcomes. E recovered it (1.384131 vs D 1.429071 and shuffled
1.432493). This is conditional classifier sensitivity, not a simulated match.

**Retrospective diagnostic only.** Both models were separately trained
and scored on legal, fully tagged attempts (63,944 evaluation balls).
Adding the actual current tags to B reduced loss from 1.258965 to 1.233063,
4/6 loss from .470851 to .456745 and wicket loss from .202991 to .201886.
Tags may reflect how outcomes were described. The diagnostic is neither
a forecast nor a causal effect. Do not compare its scores to the full sample.

**Exploratory follow-up.** With no tracking labels, adding first-ball
status and log prior non-wide attempts faced by the striker to A improved
each season (pooled 1.375773). Adding inferred free-hit status as well
gave 1.375266. Adding B's recent outcomes and bowler flag on top gave
1.374996, improving only 2023 and 2024. The incremental gain fell from
.003708 to .000270. This is not proof of a causal settling-in effect:
survival, role and game state can all influence balls faced. No change
to the simulator or match-winner model.

## Can we predict what a bowler will deliver next?

**Recent mix helped; exact order did not pass the primary test.** These
are retrospective in-play label forecasts, not predictions of intent,
scoring outcomes or winners. Fit separate multinomial regressions on 2019
through the prior season, scoring each available target in 279 matches
in 2021-24. All variants use the same deliveries within a target. Lower
mean natural log loss is better; different targets have different classes.

| Inputs | Length (67,134) | Line (67,118) | Variation (66,869) |
| --- | ---: | ---: | ---: |
| Pooled training frequencies | 1.49413 | 1.08174 | 1.68609 |
| A: bowler ID | 1.43561 | 1.06911 | 1.08043 |
| B: A + batter, bowler-phase and match state | 1.40079 | 1.05687 | 0.99435 |
| B + previous three outcomes only | 1.40029 | 1.05571 | 0.99331 |
| C: B + last ball | 1.38889 | 1.04279 | 0.90836 |
| D: B + ordered last three | 1.37977 | 1.03601 | 0.88916 |
| B + unordered last three | 1.37948 | 1.03631 | 0.89586 |
| E: D + previous completed over counts | 1.38062 | 1.03551 | 0.88295 |

The primary screen required D to beat B and the unordered model on
length, including after excluding each season's scores in turn. D minus
B was -0.02102; D minus unordered was +0.00029 (descriptive paired
season resampling interval -0.00006 to +0.00091; all 256 ordered draws).
Shuffling the lags within each window gave 1.38171. In a synthetic check
that copied the last known length with probability .75 when available,
ordered loss was 0.86876 vs 1.27466 unordered and 1.27740 shuffled.
This establishes sensitivity to a strong recency effect only.

Variation was a secondary result. D beat unordered by 0.00670 overall,
but lost by 0.00668 on the 34,668 balls following three balls from the
current bowler. In this follow-up subset D lost on all three targets
in all four seasons. At an over transition, order can help distinguish
whose deliveries are most relevant. The pooled gain is not evidence of a
bowler executing a predictable tactical sequence. These linear models
estimate separate lag effects, not arbitrary combinations of deliveries.

Only earlier deliveries enter lag features, with missing fields marked
unknown and all attempts counted, including illegal balls. Histories reset
at innings boundaries. Historical tags may capture annotation conventions;
their availability before the next ball is unverified. The next useful
test is whether the unordered history improves actual run/wicket forecasts
over the same context plus recent outcomes. No winner model was changed.

## Does batting control predict later deliveries?

**Decision: do not add these profiles to the simulator or winner model.**
The primary test added a batter's historical control by delivery zone
to a model already containing scoring and shot selection. To advance,
both label sources had to lower log loss, including after dropping any
one evaluation season from the score. Both raised it in every main season.

We forecast the existing six event categories (dot, 1-3 or 5 runs, four,
six or more, wicket, illegal delivery; wickets take precedence). The batter,
bowler, innings, phase and wickets already lost are known. This is not a
match forecast. All model variants score the same balls, including those
without annotations. Player histories use only matches completed before
the forecast date. Static player metadata is shared by all variants and
is not independently timestamped. The regressions train on 2019 through
the previous season, using the existing delivery model settings.

| Inputs (cumulative unless noted) | 2021-24 log loss | 2025-26 stale labels |
| --- | ---: | ---: |
| A: context, abilities, style and pair history | 1.386020 | 1.435553 |
| B: zone exposure, runs, bowler mix and label counts | 1.386706 | 1.435656 |
| C: batter shot mix | 1.386709 | 1.435884 |
| D: workbook control by zone | 1.387081 | 1.435745 |
| Alternate: C plus mixed-source binary control | 1.387244 | 1.435988 |
| E: D plus footwork and bowler variation | 1.387767 | 1.435660 |

The main evaluation covers 67,291 balls in 279 matches. D minus C was
+0.000373 (season resampling interval +0.000177 to +0.000586); alternate
minus C was +0.000535 (+0.000187 to +0.000974). These are descriptive
percentiles over 256 ordered draws from just four seasons. On 58,592
balls with at least 50 decayed prior paired labels, D minus C was
+0.000393. An exploratory 34,798 further balls in 148 matches tested
aging histories, not contemporary coverage. Annotations stop in 2024.

Only legal deliveries with line, length and shot recorded enter the new
profiles (105,275). Both binary rates use the same 90,080 paired records.
The six zones distinguish leg side, short, and four combinations of
fuller vs other lengths and on-stumps vs other lines. Profiles halve in
weight every 540 days and shrink toward prior values with 60 observations.
No current delivery label enters the forecast. This tests additive profile
features, not every possible interaction or the value of tracking data.

Two follow-up diagnostics, not selection criteria:

- Conditional on the **observed** zone and phase, prior batter residuals
  improved binary control loss from 0.569787 to 0.568167 for the workbook
  but worsened it from 0.620934 to 0.621323 for the mixed source (63,490
  paired deliveries). This checks repeatability, not a deployable forecast.
- Shuffling the control vectors within each match gave 1.387355 on real
  events. In one synthetic positive control with a strong dependence on
  those vectors, C scored 1.390222, D 1.381429 and shuffled 1.390572.
  This checks the classifier given a signal, not power for subtle effects,
  latent skill recovery or the accuracy of either annotation source.
