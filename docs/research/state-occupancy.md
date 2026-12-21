# Does the connected engine visit the wrong post-wicket states?

Before tracing: unmodified IPL two-over E, 11,000 windows, same seeds,
8,192 paths and accepted-path normalization per window. No entrants or
second bowler from the archive in simulation. Require all six scores
and any/2+ rates to reproduce within 1e-9. Historical counts must match
5,325 hits, 5,024 with a next attempt, 28,572 exposed attempts and 1,358
repeats. No conditioning the denominator on survival or observing over two.

Each attempt with exactly one prior dismissal in the window is exposed,
including the second dismissal. Group by scheduled position (1-3, 4-6,
7-9, 10-12), incoming vs surviving striker, and pressure (first innings,
chase below 12 required per over, chase >=12). Illegal attempts occupy
the pending legal position. For each cell let m be exposed attempts per
original window, h repeat events / attempts. Sum m*h to recover P(2+).
Use symmetric midpoint differences to allocate the simulated minus actual
gap to exposure and within-cell rate. Keep one-sided cells as an explicit
unmatched residual, never invent a hazard. Primary question: is the
within-cell term larger than exposure (paired lower endpoint of difference
positive)? Report both components, unmatched mass, both simulation halves,
innings splits and a sensitivity with exact pending position. Paired
whole-match percentile bootstrap within year (10,000 draws, seed 42);
rebuild cell ratios each draw. This is accounting, not a causal split:
early repeats themselves remove later exposures.

Also compare first-hit position, immediate next striker, remaining legal
balls and required rate at the hit, original-pair survival after six and
twelve legal balls or absorption, and over-two selection (reach, OTHER,
top predicted candidate share and observed frequency, conditional on
reaching after one wicket). Report in-sample diagnostics, not promotion.

## Result: repeat rates, not extra opportunities

Plan `15b7daf`. Same 592 fixtures and 11,000 starts. The engine generated
2.5395 exposed attempts per start vs 2.5975 recorded, but 5.5545% of
them produced a repeat vs 4.7529% recorded. No unmatched primary cells.
For matched cells, sum `(mS-mO)*(hS+hO)/2` for exposure and
`(hS-hO)*(mS+mO)/2` for rate. Each original window contributes equally,
including zeros. A repeat removes future opportunities; these are not
independent causes. Matching here does not condition on every state detail.

| Simulated minus recorded, percentage points | All [paired 95%] | First | Chase |
| --- | ---: | ---: | ---: |
| Multiple-wicket gap | +1.760 [+1.012,+2.481] | +1.231 | +2.350 |
| Exposure contribution | -.287 [-.643,+.084] | -.719 | +.194 |
| Within-cell rate contribution | +2.047 [+1.309,+2.765] | +1.950 | +2.156 |
| Rate minus exposure | +2.334 [+1.436,+3.199] | +2.668 | +1.962 |

The primary contrast is positive. The two half-sample rate terms were
+2.049 and +2.046 points. Exact position instead of bands gives -.2914
exposure, +2.0505 rate and +.0009 unmatched (0.000227 unmatched
simulated attempts per window). Rate errors occur for both surviving
strikers (5.86% vs 4.90%) and incoming strikers (5.33% vs 4.64%).
These are team wickets including non-striker dismissals.

### State diagnostics

| Quantity | Simulated | Recorded |
| --- | ---: | ---: |
| No wicket through over one or absorption | 71.95% | 72.80% |
| No wicket through horizon or absorption | 51.20% | 51.59% |
| Scheduled legal balls left at first hit, including terminal hits | 6.101 | 6.070 |
| Another attempt after first hit | 93.81% | 94.35% |
| Incoming on strike given another attempt | 86.84% | 78.64% |
| Chase requires >=12 at that attempt | 36.85% | 36.10% |
| Reach over two with one wicket, per start | 24.27% | 24.12% |
| OTHER given that decision | 11.22% | 11.80% |
| Top candidate given that decision | 50.21% | 49.04% |

Pressure is the required-rate band immediately following the dismissal
among continuing chases. The top category includes OTHER; it is chosen
from simulated conditional frequencies per window and evaluated on the
same simulated paths and corresponding recorded decisions, not evidence
of selection skill. Original-pair survival uses no team dismissal as
a proxy, not a check of exceptional retirements.

First-hit probabilities per original start, percent, positions 1-12:

| Source | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Simulated | 5.23 | 5.02 | 4.78 | 4.56 | 4.34 | 4.13 | 3.94 | 3.74 | 3.54 | 3.36 | 3.17 | 3.00 |
| Recorded | 4.63 | 5.24 | 5.15 | 4.65 | 4.03 | 3.52 | 3.85 | 4.23 | 3.77 | 3.52 | 3.14 | 2.71 |

### Exploratory strike audit after seeing the gap

IPL [changed the caught crossing rule in 2022](https://www.cricinfo.com/story/ipl-2022-new-man-on-strike-even-if-batters-cross-over-when-a-catch-is-taken-1305658).
Applying the kernel's end-change rule to the **recorded** first dismissal
and comparing the following striker role isolates mechanics from the
simulated event mix. Among ordinary catches with another attempt it
disagreed 637/1,384 times before 2022 and 0/2,219 since. For all types
the counts were 705/2,000 and 53/3,024 respectively. These are window
exposures, not independent catches. We did not feed recorded crossings
back into forecasts or change the historical model.

| Seasons | Starts | Incoming next: sim / recorded | Exposure pp | Rate pp [95%] |
| --- | ---: | ---: | ---: | ---: |
| 2018-21 | 4,490 | 86.47 / 60.25% | -.344 | +1.405 [+.229,+2.540] |
| 2022-26 | 6,510 | 87.08 / 90.81% | -.253 | +2.496 [+1.538,+3.422] |

The pooled strike gap reverses in the modern subset. The excess repeat
rate remains even where the catch rule matches. A different mix of
dismissal types, ends or timing can still change who bats next. The
era split is not a causal estimate of the effect of the rule.

### Reproduce

Run `python state_occupancy.py` after the two-over and repeat-wicket
studies. Six scores, any and multiple frequencies matched the existing
reports to 1e-9 overall and in both innings. The rerun adding the era
split reproduced the original diagnostics exactly. Local `state-occupancy.json`
stores simulator then archive; cells index position, entrant flag,
pressure and exposure/event count per start. `3` and `1` index band
width, with gap, exposure, rate, residual, rate minus exposure and two
unmatched masses. Details are summed no-hit counts at six and twelve,
scheduled balls left, continuations, entrant next, chase continuations,
high pressure, decisions after one dismissal, OTHER and leader counts.
Intervals condition on annual fits and sampled paths.
