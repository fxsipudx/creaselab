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
