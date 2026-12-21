# Where does the two-over multiple-wicket gap arise?

Diagnostic before replay. Existing E, same dated fits, 8,192 draws,
seeds and retained paths. Require reproduction of all six score columns
and aggregate wicket rates from the two previous studies. No tuning.

Across all eligible windows including early endings, let a be the rate
of any wicket, b the rate of two or more, c=b/a. For the forecast use
sums of probabilities, not the mean of ratios or selection on observed
wickets. Compare forecast F with observed O. Split bF-bO symmetrically:
`(aF-aO)*(cF+cO)/2 + (cF-cO)*(aF+aO)/2`. Report by innings, and give
95% percentile intervals from 10,000 paired match draws within year,
seed 42, rebuilding window-weighted rates and ratios in every draw.

Also partition the multiple-wicket event into mutually exclusive paths:
two or more in over 1; exactly one in each or one followed by more;
none then two or more. Over-1 absorptions contribute zero future wickets.
Within each first-wicket timing band (1-3, 4-6, 7-9, 10-12, illegal
attempts count at the pending legal position), compare repeat rates and
first-hit mass. Timing and observed-state selection preclude interpreting
these conditional diagnostics as behavioral or causal effects. No later
bowler or outcome may determine eligibility. No promotion.

## Result: repeat frequency accounts for most of the gap

Plan `3534bc4`. All 11,000 windows across 592 matches. The six E scores
reproduced to 1e-9 overall and separately by innings. All rates below
are percentages, forecast / observed. The first two columns include
all windows; the last divides column two by column one in each population.

| Panel | Any wicket | At least two | At least two given any |
| --- | ---: | ---: | ---: |
| All | 48.80 / 48.41 | 14.11 / 12.35 | 28.91 / 25.50 |
| First innings | 49.07 / 49.72 | 14.24 / 13.00 | 29.01 / 26.15 |
| Chase | 48.50 / 46.94 | 13.96 / 11.61 | 28.79 / 24.73 |

There were 5,325 observed windows with a wicket, 1,358 with at least
two. Repeated wickets contribute 1.654 of the 1.760 percentage points
of excess forecast mass (94% of the point gap, not a causal fraction).

| Percentage-point contribution | All [paired 95%] | First | Chase |
| --- | ---: | ---: | ---: |
| Total excess | +1.760 [+1.012,+2.481] | +1.231 | +2.350 |
| Any-wicket component | +.106 [-.198,+.405] | -.181 | +.416 |
| Conditional repeat component | +1.654 [+1.011,+2.289] | +1.412 | +1.933 |
| Of repeat: timing mix | +.066 [-.054,+.182] | -.026 | +.158 |
| Of repeat: within timing bands | +1.588 [+.972,+2.192] | +1.438 | +1.775 |

The last two rows sum to the repeat component, not the total. Apply
the same midpoint identity to the sum of timing shares among first hits
times conditional repeat rates per band, then multiply by mean a.

| First wicket position | First hit (% of all windows) | Repeat (% of band) |
| --- | ---: | ---: |
| 1-3 | 15.03 / 15.01 | 44.89 / 38.95 |
| 4-6 | 13.02 / 12.19 | 34.57 / 31.69 |
| 7-9 | 11.22 / 11.85 | 20.69 / 17.81 |
| 10-12 | 9.53 / 9.36 | 5.63 / 5.63 |

Of all windows, two or more in the first over accounted for 3.65%
forecast vs 2.95% observed, one then at least one 7.59% vs 6.75%,
and zero then at least two 2.86% vs 2.64%. The error therefore exists
even before the bowling change. No blanket wicket discount is supported.
Forecast and observed first hits select different states; these are
not predictions conditioned on the same observed first dismissal.
The coarse bands do not fully control opportunities or chase termination.

Run `python repeat_wickets.py` after the two-over and persistence studies.
Local `repeat-wickets.json` reports fractions, forecast then observed;
paths are ordered by first-over wickets 0, 1, 2+. Retained simulated
paths get equal weight within a window. Bootstrap intervals condition on
fitted models and simulated draws. The timing subdivision is descriptive.
