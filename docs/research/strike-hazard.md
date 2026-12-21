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
