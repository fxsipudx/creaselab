# Does the identity of the remaining XI help beyond the scoreboard?

IPL development diagnostic, not reopening the closed winner-model
selection ladder. Freeze before scoring. Forecast remaining first-innings
runs after overs 6 through 15, including final-ball wickets. Require a
regulation, complete, unadjusted first innings, no separate penalties,
valid observed rotation and known starting XIs. Stop on ambiguous prefixes.
Reconstruct unordered starters as in first-par. Apply substitutions only
through the checkpoint. Never read the next striker, incoming order,
future spells or actual total as predictors.

Annual 2018-26 test, earlier years only for fitting; player and ground
histories strictly before the fixture day. Fit separate standardized ridge
residuals (alpha 100) on top of rolling-par scaled Resource. No tuning.

- A: checkpoint, score rate, wickets and square, resource, par, venue,
  era, previous runs and dismissals, unknown replacement indicator.
- P: A plus pair progression (balls faced). B: P plus current pair
  historical batting rates. C: B plus waiting batting depth, expected
  entry order and remaining ability. D: C plus current bowling usage,
  remaining quota, historical role and ability. Keep a neutral prior
  for thin histories. Unknown replacement: integrate over unexposed
  active batters using historical slot counts plus one, removing the
  chosen player from waiting resources. Same projected bowling pool
  across both possible losses. No named Impact substitution guessed.

Primary C vs B MSE, require negative paired 95% upper endpoint and
negative change excluding 2026. Report A vs resource, P-A, B-P, D-C
and D-A, per checkpoint, and the subset following actual last-ball
dismissals. Equal checkpoint weights per fixture, then equal fixtures;
10,000 paired draws within year. Also report the IPL final after nine
overs and fixed-clock loss scenarios for each survivor. These are
model sensitivities, not validated causal player prices. No deployment.

## Decision: no supported individual price

Plan `ba211b3`. IPL 2018-26, 592 matches, 5,910 checkpoints. The
waiting-order block gave a small point improvement but failed the
uncertainty gate. Negative changes favor the added block.

| Model | Remaining-run RMSE | MSE change from preceding row [95%] |
| --- | ---: | ---: |
| Scaled Resource | 20.427 | - |
| A scoreboard/environment | 20.399 | -1.111 [-9.467, +6.764] |
| P add progression | 20.406 | +.278 [-.166, +.725] |
| B add pair history | 20.373 | -1.359 [-5.203, +2.420] |
| C add waiting resources | 20.337 | -1.465 [-7.588, +4.588] |
| D add bowling resources | 20.367 | +1.241 [-3.560, +5.999] |

Without 2026 C-B was -.278. D-A was -1.305 [-10.626, +7.930]
overall. After actual final-ball dismissals (217 checkpoints in 193
fixtures), C-B was +2.927 [-9.846, +15.664] and D-A was +6.216
[-15.682, +28.574]. The subset is too noisy to identify an advantage.

| Overs completed | n | Resource | A | B | C | D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 592 | 25.50 | 25.38 | 25.31 | 25.30 | 25.22 |
| 7 | 591 | 24.58 | 24.38 | 24.35 | 24.29 | 24.22 |
| 8 | 591 | 23.55 | 23.41 | 23.38 | 23.31 | 23.31 |
| 9 | 591 | 22.20 | 21.90 | 21.88 | 21.86 | 21.90 |
| 10 | 591 | 21.23 | 20.99 | 20.99 | 20.93 | 20.95 |
| 11 | 591 | 19.62 | 19.37 | 19.43 | 19.29 | 19.33 |
| 12 | 591 | 18.09 | 18.01 | 18.02 | 17.90 | 17.98 |
| 13 | 591 | 16.86 | 17.09 | 17.04 | 16.96 | 17.09 |
| 14 | 591 | 15.40 | 15.90 | 15.82 | 15.94 | 16.04 |
| 15 | 590 | 13.77 | 14.66 | 14.56 | 14.74 | 14.89 |

### Final sensitivity, not action value

At 70/2 after nine in 2018, D forecasts 98.73 remaining runs. Changing
only the wicket state, previous-over dismissal count and batting resources
to represent a loss at the checkpoint gives 89.29 if Shakib leaves and
88.33 if Williamson leaves. The estimated losses are 9.44 and 10.39 runs.
Both include the general wicket cost: A alone predicts 10.89 runs lost
for either, and scaled Resource 7.78. The score and clock stay fixed;
neither alternative was observed or simulates the actual last delivery.

Exploratory 1,000 whole-training-match refits of D (seed 42, fixed player
histories, inputs and resource tables) give a 95% spread of **-3.85 to
+5.47** for the additional loss of Williamson versus Shakib (point +.96).
The sign is unresolved even before allowing for misspecification. Not a
prediction interval or a causal comparison.

### Reproduction and limits

Run `python remaining_depth.py` with the local IPL archive. Output
`remaining-depth.json` includes checkpoint and last-ball subgroup results.
The resource table is fixed annually; par and role histories update on
completed earlier days. Models fit all earlier checkpoint residuals with
equal row weight. Evaluation and bootstrap weight fixtures equally.
Pair features are symmetric; rate histories are shrunk charged-run and
credited-wicket proxies, not individual dismissal probabilities. C uses
unseen count, top-seven propensity, next-slot weighted rates and weighted
depth. D uses marginal bowling capacity, usage and rates; not an exact
rotation, injury model or policy. The archive reconstructs starters,
not independently timestamped availability. One unconfirmed participant
and one invalid over stopped prefixes across the full archive. Earlier
valid checkpoints remain. Unseen substitutes and returning retirees are
not anticipated. This diagnostic does not supersede the negative
[wicket feedback study](wicket-feedback.md).
