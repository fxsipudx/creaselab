# Can we distinguish phase specialization from strike opportunity?

Development plan before scoring. Keep the over-scenarios panel, thresholds,
annual training windows, estimators and match bootstrap unchanged. Require
flat B parity with saved scores. No direct encounter features.

Compare B, phase only, strike only and both. Freeze per-match baselines
before its start day using completed earlier fixtures only. For overs
1-6, 7-15 and 16-20 separately, subtract league charges and credited
wickets per attempt (100 prior attempts at 1.35/.05) from each historical
attempt. These are usage bands, not field regulations. For each role shrink
pooled residuals with 100 zero pseudo-attempts, then shrink target-band
residuals with 100 pseudo-attempts at the pooled estimate. Preserve band
exposure; zero observations are extrapolation, not specialist evidence.

Infer strike from clean final-ball off-bat parity; abstain on dismissals,
extras and flagged exceptional running. Use +1/-1/0 on batter rows and
zero on the team row. Audit against the next recorded striker as a label
only. Do not discard mistakes. Report actual attempts faced excluding wides.

Advance phase only if both team MSE and dismissal log loss improve with
paired upper 95% endpoints below zero versus B. Advance strike separately
on the two equivalent individual endpoints versus B. Report combined
versus B as a diagnostic. Score pooled and by competition. No tuning,
no rollout or action ranking; only measured choices have labels.
