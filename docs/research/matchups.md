# Matchups and player profiles

[Research index](../../RESEARCH.md) | [Reproduction guide](../../REPRODUCE.md)

## Batter-bowler matchup study: no reliable winner improvement

The experiment uses the original chase simulator, not the rejected venue
adjustment. `transfer` is the unchanged chase forecast, `style` adds batting
hand vs bowling category, and `pair` also adds directed head-to-head history.
`coin` is 50/50. Predictions refer to the first listed team.

| Winner log loss | Matches | Chase | Style | Style + pair |
| --- | ---: | ---: | ---: | ---: |
| 2018-25 | 528 | .705406 | .705898 | .705400 |
| 2026 exploratory | 73 | .688194 | .687060 | .688623 |

For 2018-25, style minus chase was +.00049 (paired season bootstrap 95%
interval -.00193 to +.00276). Pair minus style was -.00050 (-.00265 to
+.00148). Neither interval excludes zero. Both variants picked 45 of 73
winners in 2026 versus 43 for chase, but pair had worse probability loss
than chase. This season has been examined repeatedly and is not a new test.
All 601 control probabilities matched `chase-results/` exactly. At 4,096
draws, small differences can reflect Monte Carlo noise.

### Inputs and interpretation

[cricketdata player_meta](https://pkg.robjhyndman.com/cricketdata/reference/player_meta.html)
is a 24 March 2025 snapshot of ESPNCricinfo profiles. Match by Cricsheet ID,
never name. Only batting and bowling styles are used. The local CSV covers
782 of 809 roster IDs. It is not a historical profile feed, so earlier
forecasts assume static attributes and are retrospective. Verify source
terms before redistribution; the CSV is excluded from version control.

Across 144,671 non-Super-Over deliveries in evaluated matches, 140,502 had
both a known hand and an unambiguous bowling category. Right/left pace,
offbreak, legbreak, left orthodox and left wrist spin are separate. Missing
or mixed styles get no style adjustment. Only 16.6% of deliveries had 12+
prior balls from the same bowler to the same batter in that phase. These
are coverage diagnostics, not inputs based on actual future matchups.

For each phase, use only prior completed IPL games. Estimate the expected
outcome distribution from batter and bowler marginal frequencies smoothed
toward the population (160 deliveries each). Shrink joint frequencies
toward this independence estimate (900 deliveries for styles; 160 for
specific pairs, with style already included in the pair expectation).
Multiply simulated rates by the joint-to-expected ratio and renormalize.
These are fixed assumptions. Neutral substitute proxies get no adjustment.
Actual batting order, bowling allocations and selected substitutes are not
provided to the simulator. Matchup selection by captains may still confound
observed rates. A direct delivery-level comparison would distinguish poor
interaction estimates from poor forecasts of who faces whom.

### Reproduction

Use the six ZIPs listed above. If `player_meta.csv` is missing, fetch it
from `https://cran.r-universe.dev/cricketdata/data/player_meta/csv` and
compare SHA256 with `matchup-results/manifest.json`; the live file may change.

```sh
python matchup_study.py --fixture example.json
python matchup_study.py --out matchup-replay
python -m unittest
```

## Dynamic player profiles: stop at the delivery test

Can player tendencies predict how two players interact before their first
IPL meeting? The tested interactions **worsened** predictions. They were
not added to innings simulation or match forecasts.

Run `python delivery_study.py --out delivery-replay` with the IPL ZIP and
player metadata described above. `delivery-results/rows.json` contains
match-level counts and summed natural log losses. The `unseen` rows are
a subset of `all`; never add them together. `metrics.json` has weighted
averages, annual splits and paired intervals. These six-class delivery
losses are not comparable to binary winner losses or nine-class simulations.

| Delivery log loss | n | Ability | + style | + history | + interactions |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018-25 first meetings | 55,013 | 1.404046 | 1.403739 | 1.403531 | 1.404402 |
| 2018-25 all | 127,655 | 1.374996 | 1.375004 | 1.375015 | 1.375800 |
| 2026 first meetings | 7,989 | 1.465623 | 1.464964 | 1.464768 | 1.466513 |
| 2026 all | 17,523 | 1.447395 | 1.447081 | 1.447323 | 1.448429 |

Primary test: first meetings in 2018-25. Interaction minus history was
+0.000871 (95% paired season bootstrap +0.000556 to +0.001113; 5,000
resamples, eight seasons). It was worse in seven of eight seasons. The
advance criterion required a negative interval against the best control.
2026 is exploratory. Secondary check: official style vs ability improved
first meetings by 0.000308, but not the aggregate. This small subgroup
result is exploratory, not evidence of better winner predictions.

### Design and limits

- First meeting means no earlier completed IPL match with this directed
  batter-bowler pair in any phase. All their deliveries in that match
  qualify. Same-day games cannot train each other. A first meeting can
  involve a debutant, who receives a zero profile. Exact-pair inputs are
  neutral for unseen pairs, but fitting with them on other matches can
  change the remaining coefficients.
- Condition on the actual batter, bowler, innings, phase and pre-ball wicket
  bucket. This is a diagnostic, not a pre-match forecast. Include regulation
  deliveries even in undecided matches. Outcomes: dot, 1/2/3/5 runs, four,
  six or more, dismissal, illegal extra. Dismissals take precedence.
- Profiles are separate for batting and bowling. Accumulate deviations from
  expected outcome frequencies by phase, innings/wickets, venue and season,
  subtracting the opposing player's prior phase residual. Role histories
  have a 540-day half-life, with 100 phase and 150 pooled pseudo-deliveries.
  These describe outcomes, not physical delivery characteristics.
- Fit standardized multinomial logistic models on the preceding six seasons,
  then evaluate the next season. Profiles update after completed matches.
  All models include individual profiles and context. Add log style factors,
  incremental pair factors and finally 36 products of the two pooled
  six-component profiles. This tests one interaction design, not whether
  every possible player representation fails. The same retrospective
  metadata caveat applies as in the matchup study.
