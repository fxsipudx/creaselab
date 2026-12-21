# Does enforcing legal rotations improve remaining-run forecasts?

Freeze before scoring. Reuse [remaining depth](remaining-depth.md) IPL
first-innings panel (2018-26, 592 fixtures, 5,910 active checkpoints
after overs 6-15). Keep its eligibility, labels, as-of histories, annual
earlier-season standardized ridge fits (alpha 100) and scaled resource
offset. Require A RMSE parity within 1e-9. No chase or winner-model use.

- A: unchanged scoreboard/environment.
- N: add nominal bowling reserve. One ticket per unspent over up to
  four per bowler. Draw uniformly without replacement to over 20.
- F: same tickets, conditional on legal full rotations: nobody from
  the last over starts, no consecutive assignments. Compute exact
  marginals; no actual future spells, captain model or skill optimization.

Use the reconstructed active fielding XI through the cutoff. Proxy
pool: already used or at least 60 earlier bowling attempts. If no full
legal rotation exists, expand both models to the active XI; report how
often. Never drop a forecast for insufficient proxy resources. Average
shrunk phase run and wicket residuals, reliability n/(n+100) and already
used indicator over assigned slots, separately for remaining middle
and death overs (16-20). Zero for an empty phase. Report mean shift in
expected allocation (half L1 in overs across bowlers and phases).

Primary F-N and F-A remaining-run MSE: require both upper paired 95%
endpoints below zero and both point changes negative excluding 2026.
Average checkpoints within match, then matches equally. Rebuild with
equal checkpoint weights as sensitivity. Whole-match percentile bootstrap
within season, 10,000 draws, seed 42. Report N-A and checkpoint RMSE
descriptively. Failure means no action pricing from this representation.
