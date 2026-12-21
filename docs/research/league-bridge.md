# Does bowling performance transfer differently by competition?

Freeze before scoring. The earlier [pooled test](death-order.md) found
outside experience for 365 of 604 starts but no reliable improvement over
IPL-only ratings. Test one change: a common run-concession slope versus
partially pooled source-specific slopes.

**Direct test.** First recorded non-super IPL bowling date, either innings.
Freeze BBL/CPL/PSL/SMAT history once, before that date, by registry ID.
Use the existing delayed release clock and each competition's own pre-day
phase norms. No future external updates. Predict average charged runs
minus IPL phase norm per attempt over the first up to 60 attempts in
that debut calendar year. Include short careers; never condition on
returning or completing 60. One observation per bowler, equal weight.
Only covered players fit the bridge. Earlier debut years only, 2018-26
evaluation. Missing outside evidence is not a zero performance rating.

- X: experience (per-source log1p attempts divided by 5 and aggregate
  phase shares with 30 prior attempts).
- P: X plus summed external charged-run residuals divided by combined
  attempts + 100. One shared slope.
- H: P plus each source's contribution to that same pooled rate. Thus
  an unseen source inherits the common slope. Scale rates in tenths of
  a run per attempt. Ridge alpha 10, unpenalized intercept, shared
  slope plus deviations penalized four times as strongly (half columns).
  No tuning or raw inter-league strength ranking.

Require H minus both P and X MSE upper paired 95% endpoints below zero
and negative points without 2026. Resample players within debut year
10,000 times, seed 42. Report annual support, slopes, coverage and
predictions without using those diagnostics to select a model.

**Downstream check.** Reproduce frozen IPL role C and performance D
on the 604 limited-history starts. Add one pre-debut prediction (X/P/H)
to D in separate standardized ridge fits, alpha 100. Zero correction if
uncovered or no prior bridge fit; issue historical training features
out of season too. Fit on earlier IPL seasons, apply the extra feature
only at <60 prior IPL attempts. Evaluate next-over team runs by match
and by player, including debut-date starts separately. No advance unless
direct test passes and H beats C/D/P with negative match MSE upper bounds
and negative changes without 2026. Selected IPL entrants only, not all
domestic players; no deployment or causal claims.
