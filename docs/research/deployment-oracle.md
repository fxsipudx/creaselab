# Does revealing the starting bowler improve the scoring representation?

Freeze before scoring. Diagnostic only; never use oracle inputs at issuance.
Keep the IPL [deployment-to-runs](deployment-runs.md) design, including
pre-day ratings, earlier-season deployment predictions from 2011, annual
ridge fits (alpha 100), remaining team runs and 2018-26 evaluation at
6/10/15. Compare A scoreboard, R role, C behavioral and O oracle.

1. Primary: all checkpoints with a next delivery. Reveal only its bowler
   to O. Spend that over and re-simulate the rest under C, same later
   random draws, unchanged cutoff pressure and player ratings. If outside
   the XI, rate this starter from prior history only and keep the original
   pool for the suffix. No knowledge of later substitutions or splits.
2. Secondary: require over 20 to have started, even if partial. On this
   restricted population refit **all** arms and compare O (all actual
   remaining over starters) and the next-only oracle. No shortened vectors,
   zero padding of unreached overs or future run, dismissal or delivery
   counts as features. One unit per starter even on a split over.

For each oracle require negative upper paired 95% endpoints vs A/R/C
in match-weighted MSE and negative differences excluding 2026. Average
within match first; 10,000 whole-match draws within year, seed 42.
Report equal-checkpoint and cutoff sensitivities. Compare full minus
next only within the same survivor panel. Require prior A/R/C RMSE
parity to 1e-9 on the original panel. Report selection and off-roster
counts. Future choices respond to events: not a causal effect, a bound
on all models, or a promotion test.
