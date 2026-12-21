# IPL catch handoff and separate wicket risk

Before scoring, 2018-26, same connected two-over E and observed delivery
panels. Fit on strictly earlier IPL seasons only. Historical corrections
are opt-in research arms. Do not change published controls or live use.

1. For 2018-21 estimate the ordinary caught share of the merged zero-run
   striker dismissal key and crossing given an ordinary catch from the
   original annual delivery training population. Infer crossings only
   from unambiguous next pairs within that innings, reversing end changes
   at six legal balls. Pool positions with Beta(1,1) smoothing for crossing;
   missing next pairs are unknown, not non-crossings. Split only the
   corresponding mass, preserve class and free-hit probabilities. From
   IPL 2022 use the original law exactly. Check conditional next-striker
   Brier on recorded ordinary catches, the unconditional simulation's
   entrant share given continuation, and changes to CRPS and 2+ loss.
2. Compare the rule-aware joint model J, its frozen nested two-intercept
   calibration K and separate binary hazard H. H fits a standardized
   binary ridge (C=.01) on the same annual training features and team
   dismissals including illegal run-outs, excluding free-hit attempts.
   On free hits retain J exactly. Otherwise replace total wicket mass
   with the binary probability, preserving conditional outcome ratios
   for dismissals and survivors. No change to entrant representations.
3. Primary H vs both J and K: require negative upper paired 95% endpoints
   for observed post-wicket binary loss and two-over 2+ log loss under
   both match and exposure weighting. No point deterioration on broad
   wicket/class loss or run MSE, or two-over CRPS or 25+ Brier. Report
   eras separately. Same 8,192 draws per window, bootstrap 10,000
   whole matches within year (seed 42). Reproduce original control scores
   to 1e-9. This tests separate risk estimation, not a claim that one
   statistical architecture is intrinsically superior.

## Findings

Plan `c723bd0`. Use the historical mixture as a research sensitivity,
not as a reconstruction of individual catches. Do not promote H.

### Strike after a dismissal

The [IPL rule changed in 2022](https://www.cricinfo.com/story/ipl-2022-new-man-on-strike-even-if-batters-cross-over-when-a-catch-is-taken-1305658).
Before that, if the survivor faces the next attempt mid-over we infer
crossing; after ball six reverse that indicator. Require the survivor
but not the dismissed striker in the next pair. These are inferred ends,
not observations of the runners. Pooling ignores shot type and context.
Only ordinary `caught` is modeled, not caught-and-bowled or run-outs.

| Test season | Prior identifiable catches | Estimated crossing | Split of merged key |
| --- | ---: | ---: | ---: |
| 2018 | 2,921 | 55.87% | 36.52% |
| 2019 | 3,235 | 54.68% | 36.08% |
| 2020 | 3,569 | 53.88% | 35.88% |
| 2021 | 3,887 | 53.36% | 35.81% |

On 1,312 identifiable 2018-21 catches from the delivery panel, conditional
next-striker Brier fell from .455793 to .256102. A fair coin scores .25:
the historical mixture improves on never crossing, not on that simple
alternative. The 1,312 catches are not the overlapping first-wicket
exposures used in the earlier strike audit.

| Incoming next given continuation | Original | J | Recorded |
| --- | ---: | ---: | ---: |
| 2018-21, 4,490 starts | 86.47% | 60.12% | 60.25% |
| 2022-26, 6,510 starts | 87.08% | 87.08% | 90.81% |

J uses the identical original paths from 2022. The earlier aggregate
agreement does not imply correct individual assignments. In 2018-21,
equal-match CRPS changed by -.000199 [-.001202,+.000770] and 2+ loss
by -.000012 [-.000136,+.000110]. The mechanics change did not resolve
the excessive repeat-wicket rate.

### Independent hazard

98,623 attempts, 28,572 post-wicket exposures, 11,000 starts across
592 fixtures. Scores below weight matches equally; frequencies weight
windows. Observed 2+ rate 12.345%. J and original are identical for
observed attempt forecasts where the actual striker is already known.

| Model | Post wicket loss | All wicket loss | Run MSE | Two-over CRPS | 25+ Brier | 2+ loss | 2+ rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| J joint | .207080 | .208965 | 2.712966 | 3.619361 | .127024 | .366030 | 14.123% |
| K two offsets | .207154 | .208942 | 2.712864 | 3.618916 | .126984 | .365505 | 13.342% |
| H separate | .206929 | .208949 | 2.712623 | 3.619627 | .127084 | .365493 | 14.133% |

| Primary loss change [paired 95%] | Equal matches | Equal exposures |
| --- | ---: | ---: |
| Post H-J | -.000151 [-.000365,+.000058] | -.000122 [-.000266,+.000022] |
| Post H-K | -.000225 [-.000569,+.000114] | +.000260 [+.000022,+.000493] |
| 2+ H-J | -.000537 [-.000962,-.000140] | -.000298 [-.000606,+.000015] |
| 2+ H-K | -.000012 [-.000843,+.000775] | +.000684 [+.000011,+.001354] |

Only one of eight comparisons cleared its endpoint. H also missed the
CRPS and 25+ point guardrails vs K. The equal-match 2+ H-J change was
+.000262 in 2018-21 and -.001067 in 2022-26; modern H-K was -.000371
[-.001473,+.000681]. Post-wicket H-J changes were -.000174 and -.000137
respectively. H-J all-attempt run MSE improved by .000343, but H increased
two-over CRPS in the early era by .001833 [+.000366,+.003345]. No
post-hoc era selection. Intervals condition on earlier fits and sampled
paths; all seasons are development data.

### Reproduce

Run `python strike_hazard.py` after the original and hazard calibration
replays. The eighth linear predictor is binary log odds, not a softmax
class. H retains J's event ratios within the permitted dismissal and
non-dismissal sets. K uses the nested offsets from the unchanged joint
delivery law. Maximum rejected path fraction across arms was .4395%.
Original connected scores and previous delivery controls matched to
1e-9. `strike-hazard.json` stores original/J/K/H in order; contrasts
are J-original, H-J, H-K. Delivery columns are wicket loss, class loss,
run MSE, predicted and actual wicket. Paths append simulated and actual
continuation and incoming-next masses, then observed 2+, to `two_over.metrics`.
