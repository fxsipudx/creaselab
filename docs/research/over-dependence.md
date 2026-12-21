# Is the IPL high tail missing within-over dependence?

Development protocol before fitting. Reuse the 11,478 supported IPL overs,
592 fixtures, original training panel, seven classes, prior-year refits,
actor features and deterministic recursion of over-distribution. Reproduce
the pressure scores. Keep all choices fixed, no deployment.

Primary: mix two equally likely over-wide scoring environments, held fixed
throughout each simulated path. Perturb class probabilities p by
plus/minus a*p*(v-p.v), v=(0,1,2,4,6,0,1)/6. Each actor's starting
probabilities average to p. Estimate a in [0,1] by prior-year training
likelihood of the observed class sequences conditional on their actor
paths (no future test sequences); include a=0. Average the two unnormalized
team distributions before conditioning on retaining at most six illegals.
Require both 15+ Brier and CRPS paired 95% upper endpoints below zero
and smaller absolute 15+ calibration gap. Report 0-4, dismissal and
20+ calibration, by-innings residuals and fitted strengths. Equal over
calibration, equal fixture scores, 10,000 paired draws within year.

Secondary diagnostics: compare next-attempt log loss using the frozen
pressure model, a refit appending within-over legal balls, runs,
dismissals, updated chase requirement/rate and free hit, and a separate
refit appending previous attempt class alone. Reset at every over.
Use only observed earlier deliveries, not these diagnostics for an
over-start forecast. Report mixture sequential loss updating the hidden
environment from previous outcomes only. Conditional class scores, not
causal effects or proof of rhythm. Other leagues only if primary passes.

## IPL result

Plan `08c2da1`. The new model passed the joint criterion but not all
calibration diagnostics. Prior-year estimates of a ranged from .4990 to
.5123. Class probabilities average to the control at the start of an over;
the distribution of scores and even the mean can change as strike,
dismissals, extra attempts and chase completion depend on earlier outcomes.
An equal mixture of over environments is not an independent coin flip on
each delivery. For example, six independent dot/six trials with p=.5 give
variance 54 runs squared, versus 121.5 when the whole over draws p=.25 or
.75. Both average 18 runs. This identity is tested without archive data.

| Fixture-weighted score | Pressure | Mixture | Paired change [95%] |
| --- | ---: | ---: | ---: |
| CRPS | 2.471738 | 2.470268 | -.001470 [-.002446, -.000481] |
| 15+ Brier | .105250 | .105024 | -.000226 [-.000336, -.000116] |

Both gains are small. The original distribution report used equal overs
for Brier diagnostics; here the primary Brier comparison weights fixtures
equally. CRPS and pressure delivery loss reproduce within 1e-9.

| Equal-over frequency | Pressure | Mixture | Observed |
| --- | ---: | ---: | ---: |
| 15+ | 11.84% | 12.54% | 13.43% |
| 15+ first innings | 12.70% | 13.41% | 15.14% |
| 15+ chase | 10.85% | 11.55% | 11.47% |
| 20+ | 2.49% | 2.99% | 3.21% |
| 0-4 | 18.30% | 19.29% | 18.37% |
| Any dismissal | 28.46% | 28.40% | 28.25% |

The over-wide mixture closed 44% of the 15+ frequency gap but increased
the quiet-over error. First innings still undershoot 15+ by 1.73 points;
chases overshoot by 0.08 points. The pattern is not a reason to inflate
both tails further. It also does not identify whether unmeasured player,
venue, strategy or execution differences drive the dependence.

## Next-attempt diagnostics

| IPL seven-class log loss | Score | Change vs pressure [95%] |
| --- | ---: | ---: |
| Frozen pressure | 1.537423 | reference |
| Inferred over environment | 1.536974 | -.000449 [-.000708, -.000202] |
| Updated state | 1.535263 | -.002160 [-.002725, -.001632] |
| Prior attempt class | 1.536132 | -.001290 [-.001773, -.000803] |

The next-attempt scores use the observed pre-ball actor, with incoming
batters represented by the neutral profile as before. The sequential
mixture loss uses the likelihood of the entire sequence, equal to the
product of predictive probabilities updated from earlier classes. No
posterior from a completed test over enters the opening forecast. The
updated-state model includes free hits; a gain need not imply momentum.
Neither refit has been propagated to over-start scores. That would require
updating along simulated paths rather than replaying observed scores.

## Reproduction

Run the [pressure comparison](over-distribution.md) first, then
`python over_dependence.py ipl`. Replace `ipl` by the desired league.
`dependence-<league>.json` scores list control/mixture CRPS, control/mixture
15+ Brier, then the four log losses in table order. Changes and intervals
list CRPS, Brier and three diagnostic differences. Calibration values list
control, mixture, observed. The two environments are combined before
renormalization. IPL maximum omitted probability beyond six illegal
attempts was .00340. The method inherits the original event and strike
approximations. Strength uses in-sample fitted logits on prior years only.
Intervals reflect scoring variation, not refit uncertainty or independent
prospective evidence.

## Unchanged replications

| League | CRPS change [95%] | 15+ Brier change [95%] | 15+ control / mixture / observed | Pass |
| --- | --- | --- | --- | --- |
| BBL | -.001106 [-.002140, -.000054] | -.000227 [-.000345, -.000106] | 8.29 / 9.04 / 9.84% | yes |
| CPL | -.001493 [-.003580, +.000620] | -.000494 [-.000694, -.000296] | 9.62 / 10.40 / 12.51% | no |
| PSL | +.001568 [-.000514, +.003692] | -.000147 [-.000367, +.000062] | 10.73 / 11.68 / 11.94% | no |
| SMAT | -.003954 [-.006306, -.001722] | +.000025 [-.000175, +.000207] | 12.87 / 13.21 / 12.94% | no |

BBL also overpredicted quiet overs (20.12% vs 19.02%). The updated-state
next-attempt model improved versus frozen pressure in BBL, CPL and PSL
with negative upper endpoints; SMAT's interval included zero. This is
not a test of a sequential over-start policy. Keep the live path unchanged.
