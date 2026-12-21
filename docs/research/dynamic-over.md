# Can delivery updates improve a forecast made before the over?

Before scoring: reuse the over-dependence panel, prior-year fits, event
kernel, strike and support rules. IPL primary, unchanged replications in
BBL, CPL, PSL and SMAT. Compare the six-feature updated-state refit from
that study with the frozen pressure control and over-wide mixture. No
mixture in the new arm. Recompute legal count, runs, falls, remaining
requirement, pace and free hit on every hypothetical path, never from
future observed deliveries. Retain the original actor profiles, neutral
replacements, opening state features and six-illegal cap.

Advance only if both CRPS and 15+ Brier paired 95% upper endpoints are
negative versus **both** comparators. Equal match weights, 10,000 paired
fixture resamples within year. Reproduce previous controls and observed
prefix log loss. Report equal-over 0-4, 15+, 20+ and any dismissal
calibration, separately by innings, omitted mass and kernel timing.
Separately test whether adding the previous attempt class to updated state
improves observed next-attempt log loss; this is not an over-start input.
No tuning, causal claims, action recommendations or live deployment.

## Result: IPL only

Plan `9a5f920`. All 28,520 supported overs in 1,736 matches. Each league
reproduced both prior CRPS and Brier scores and the prior dynamic
next-attempt loss within 1e-9. Changes below are dynamic minus comparator,
lower better. Brier refers to the event of at least 15 runs in the over.

| League | CRPS vs frozen | Brier vs frozen | CRPS vs mixture | Brier vs mixture | Pass |
| --- | ---: | ---: | ---: | ---: | --- |
| IPL | -.002860 | -.000339 | -.001391 | -.000112 | yes |
| BBL | -.001075 | -.000199 | +.000031 | +.000028 | no |
| CPL | -.002860 | -.000557 | -.001367 | -.000063 | no |
| PSL | +.000567 | -.000184 | -.001001 | -.000037 | no |
| SMAT | -.003956 | +.000138 | -.000002 | +.000114 | no |

IPL dynamic CRPS was 2.468878 and Brier .104911. The paired intervals
for the four differences in table order were [-.004330, -.001429],
[-.000480, -.000198], [-.002348, -.000467] and [-.000178, -.000049].
These are small score gains. BBL and CPL improved 15+ Brier against
frozen pressure, but neither beat the mixture on both scores. In CPL
the frozen CRPS comparison's upper endpoint was +.00000279, not negative.

### IPL calibration

| Event | Frozen | Mixture | Dynamic | Observed |
| --- | ---: | ---: | ---: | ---: |
| 15+ | 11.84% | 12.54% | 12.62% | 13.43% |
| 15+ first innings | 12.70% | 13.41% | 13.50% | 15.14% |
| 15+ chase | 10.85% | 11.55% | 11.60% | 11.47% |
| 20+ | 2.49% | 2.99% | 3.09% | 3.21% |
| 0-4 | 18.30% | 19.29% | 19.49% | 18.37% |
| Any dismissal | 28.46% | 28.40% | 28.75% | 28.25% |

Better scores do not mean all risks are better calibrated. First-innings
15+ overs are still understated, quiet overs are overstated, and the
dismissal frequency is further from observed than either comparator.
For the 2018 IPL final at 70/2, conditional on Chahar starting, the
dynamic model assigned 6.59% to 15+, 19.74% to 0-4 and 18.24% to a
dismissal. Observed three runs, no wicket. This is not an action ranking.

### Does the preceding attempt still help?

IPL delivery log loss changed from 1.535263 to 1.534740 after adding the
last attempt's class to the updated state (change -.000523, paired 95%
[-.000831, -.000208]). All four replication intervals included zero.
This conditional diagnostic uses recorded pre-attempt actors. It does
not establish momentum or an improvement to the over-start forecast.

### Mechanics and reproduction

Run `python dynamic_over.py ipl` after [over-dependence](over-dependence.md);
repeat with `bbl`, `cpl`, `psl`, `sma`. The standardized regression is
split into three fixed actor logit vectors and six unscaled coefficients
per class. The recursion applies them to the current branch before each
attempt, normalizing over permitted events on free hits. The pre-over
features are retained, not overwritten. Only the diagnostic fits read
observed test prefixes. The control is recovered at zero slopes with
matching intercepts. A separate test enumerates all 64 dot/single paths.

`dynamic-<league>.json` lists CRPS then Brier (frozen, mixture, dynamic),
then observed-prefix log losses without/with previous class. Changes and
intervals follow the first table then the diagnostic. Calibration arrays
use the second table's order, including innings splits. Median warm kernel
wall times under concurrent replay, excluding fits: IPL 9.49 ms, BBL 5.55,
CPL 5.41, PSL 5.46, SMAT 4.58. Maximum omitted probability beyond the
six-illegal-attempt cap was .00552. Team scores use renormalized retained
mass. The model inherits neutral replacements, fixed player profiles,
approximate end changes and prior-year empirical event splits. Intervals
do not cover model search or independent future seasons.
