# Reproducing CreaseLab

[Offline audit](#audit-without-training) | [Setup](#full-setup) |
[Core replay](#test-and-recreate-the-core-backtest) |
[Optional experiments](#optional-studies) | [Output keys](#reading-the-results)

## Audit without training

`python verify_evidence.py` checks the three output file hashes in
`evidence/manifest.json` and recomputes the metrics with Python's standard
library. `evidence/winners.csv` has one row per decided match. `y=1` means
`team_a` won. All probabilities refer to `team_a`. `pre_trees` is pre-toss;
`break_simple` uses the actual first score and is blank for ineligible
matches. Other probabilities are post-toss. `post_fixed`, `constant` and
`dynamic` compare wicket penalties. `linked`, `domestic`, `shuffled` and
`franchise` are the lineup variants. Tied predictions count as half correct.

`evidence/remaining.csv` reports actual runs still to score and three
estimates at 6, 10 and 15 completed overs. An innings must reach the
checkpoint; a complete first innings can qualify even without a winner.
The match IDs and results derive from [Cricsheet](https://cricsheet.org/)
under the [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/).
Forecasts and summaries are CreaseLab calculations, not Cricsheet endorsements.

The package covers selected results, not every study or interval. Input
hashes record the replay; the offline checker does not require the inputs
or certify that the forecasts were recorded before play. For a new export,
use a clean working copy without the existing `evidence/` directory, run
the core, resource and lineup backtests below with their default output
paths, then `python export_evidence.py`. The export also refits the
innings-break control. It expects the reference match counts and refuses
to overwrite a previous export. A live download may not match this snapshot.

## Full setup

Run scripts from the repository root in the Python 3.11 environment
described in the [README](README.md). Start with a clean checkout.
Commands below assume that `ipl_json.zip` has already been downloaded.
The scripts use local files, not credentials or a running service.

## Test and recreate the core backtest

The profile tests need a player metadata CSV even when using synthetic
players. Download it once from the [cricketdata package](https://pkg.robjhyndman.com/cricketdata/reference/player_meta.html).

```sh
curl -fsSL https://cran.r-universe.dev/cricketdata/data/player_meta/csv -o player_meta.csv
python -m unittest
python forecast.py validate --out backtest
python forecast.py holdout --out holdout
```

The final two commands generate the filenames used as controls by later
studies. Do not overwrite previous runs. Use a separate checkout for
another complete run. The original input checksums were:

| File | SHA-256 |
| --- | --- |
| `ipl_json.zip` | `46ff2f5e41147510a55502e52ea8761b216a319974cad907d6ff2d8c2d4be495` |
| `player_meta.csv` | `e3488fc62bc02a740a3afd0618d751b71920fe8cf9023631a37b923283056718` |

Live downloads change. A different hash means a different input snapshot;
scores can change even when the code does not. The original IPL archive
contained 1,243 matches. See [Cricsheet](https://cricsheet.org/) for
coverage, attribution and data licensing.

## Optional studies

Use the individual guides for the [v1 ledger](INPLAY.md), [v2 curve](SCOREBOARD_V2.md),
[bowling reserve](BOWLING.md), [next over](NEXT_OVER.md) and
[tracking audit](TRACKING_RESEARCH.md). The tracking audit requires a network
connection. The other sections below describe independent experiments;
you do not need to run them all to use the forecast CLI.

### Local shot-label audit (no training)

Use the [2018-24 workbook](https://github.com/mansari40/DataScienceLab-T20Cricket-Project/blob/0f5d3f7e919e6bb992432e008b3c1a1410ea1f29/IPL_2018_2024.xlsx)
from Sai Arun, Mustafa and Mitali. Keep the workbook outside the repository.
With `ipl_json.zip`, `player_meta.csv` and the optional `openpyxl` package:

```sh
python shot_audit.py /path/to/IPL_2018_2024.xlsx
```

This creates a local, ignored `.local_verified_shots.csv` without overwriting.
The key is Cricsheet match ID, one-based innings, over and delivery ordinal
including illegal deliveries. Reject nonunique keys, require matching
player IDs and total, wide and no-ball runs. Among 110,380 regulation
deliveries, 110,348 matched and 107,281 had all four fields. These are
retrospective labels, not data available before the ball. Do not use the
workbook's win probabilities or predicted scores as predictors.

An independent alignment check used [Himanish Ganjoo's public Mixed Format
Ball-By-Ball Data](https://himanishganjoo.com/cricket-data/), competitions
`IPL 2019` through `IPL 2024`. Resolve each fixture ID using its nonmissing
dates and unordered team pair, requiring exactly one Cricsheet match.
Reject duplicate delivery keys and check batting team, total runs, extras
and batter runs. Among 92,668 paired nonmissing binary control labels,
9,507 differed. Do not treat either source as ground truth. Public access
does not establish commercial or redistribution rights for upstream data.

### Historical control study

In addition to `.local_verified_shots.csv`, keep the mixed-format subset
in `.local_ipl_labels.csv` (ignored). From the author's mixed-format CSV,
filter `competition` to exactly `IPL 2019` through `IPL 2024`. Preserve
blank dates and original order. Keep the columns `fixtureId`, `team1`,
`team2`, `matchDate`, `inns`, `battingTeam`, `over`, `ball`, `runs`,
`runs_scored`, `extras`, `variation`, `foot`, `control` and `ctrl`.
Use integer strings for identifiers, indices and binary flags. The local
snapshot has 95,872 rows, of which 94,573 align; 92,668 have both binary
labels before the legal-ball and complete-feature filters. These alignment
checks do not independently verify player IDs in the mixed file.

```sh
python -m unittest test_shots
python shot_study.py --out shot-results
python control_repeat.py
python control_recovery.py
```

The study writes match-level summed losses, metrics and SHA-256 input
hashes into a new directory. The two diagnostics print JSON and JSON
lines respectively; the recovery seed is 42. See [research notes](docs/research/delivery.md#does-batting-control-predict-later-deliveries).

### In-play player comparison

With the five domestic archives and pinned requirements:

```sh
python -m unittest test_scoreboard test_challenger
for league in ipl bbl psl cpl sma; do
  python scoreboard.py --league "$league"
  python challenger.py --league "$league"
done
```

Both commands require fresh output directories per league. Skip the
first command inside the loop if its saved predictions are available.
The challenger recomputes A, requires exact equality with the saved
rows, fits B on the same yearly splits and calls the frozen paired
comparison. Outputs under `challenger-results` include predictions,
metrics and input hashes. See [protocol](INPLAY.md) and
[development results](docs/research/in-play.md#does-player-information-beat-the-in-play-scoreboard).

### Airport weather and probability blend

Use `ipl_json.zip`, `player_meta.csv`, the pinned requirements, `requests`
and `catboost==1.2.8`. Run from the repository root:

```sh
python weather_fetch.py
python weather_data.py
python -m unittest test_weather
python weather_study.py
python blend_check.py
```

The fetcher caches ESPN schedules and IEM observations under ignored
`weather-results/`. Respect service limits; after incomplete transfers
rerun later to fill missing files. Inspect coverage before fitting:
the snapshot used 609 matched games. Remote archives may change.
The corrected run uses a fresh `weather-results/benchmark` directory
(`--out` to change), with hashes, joined observations, exclusions,
annual probabilities, match sums and metrics. Do not use the discarded
local `study` run: an early thermal prefix collided with watched balls.
`blend_check.py` requires only the IPL archive and model dependencies
and prints the unrestricted comparison. See [research notes](docs/research/in-play.md#do-pre-start-airport-observations-improve-chase-predictions).

### Matched architecture benchmark

Install the optional tree dependency alongside the pinned requirements.
Use the same domestic archives as the progression study.

```sh
python -m pip install catboost==1.2.8
python -m unittest test_architecture
for league in ipl bbl cpl psl sma; do
  python architecture_study.py --league "$league"
done
python architecture_study.py --league ipl --synthetic
python architecture_sensitivity.py
python architecture_remaining.py
```

Fresh `architecture-results/<league>` directories contain match sums,
probabilities, calibration in 5-point bins, metrics and manifests.
Sensitivity consumes the real runs (same source archives required).
It expands the primary grid of C=.01/.1/1 and 60/150/300 trees and
checks annual IPL refits using the original settings. The last command
fits separate remaining-run regressions. [Research notes](docs/research/in-play.md#does-nonlinear-prediction-beat-a-refreshed-baseline).

### Shared match conditions

```sh
python -m unittest test_environment
for league in ipl bbl cpl psl sma; do
  python environment_study.py --league "$league"
done
python conditions_check.py
```

Each competition uses its Cricsheet ZIP and creates a fresh folder under
`environment-results/` (override with `--out`). `matches.json` records
actuals and predictions in runs, boundaries, wickets order plus the
earlier donor ID. Cuts 3/6/10/15 score the remaining first innings;
20 denotes the innings break even for an all-out side. `metrics.json`
reports RMSE, paired year resampling and omitted-year differences.
`conditions_check.py` prints the IPL raw-rate and synthetic checks.
See [research notes](docs/research/in-play.md#do-first-innings-surprises-predict-the-chase).

### Batting depth

Use the five domestic Cricsheet archives. Run from the repository root:

```sh
python -m unittest test_depth
for league in ipl bbl cpl psl sma; do
  python depth_study.py --league "$league"
done
python depth_recovery.py
python waiting_era.py
python waiting_check.py
```

Each run creates a fresh `depth-results/<league>` directory (override
the parent with `--out`). Match records contain sums; `runs` in the
metrics report is mean squared error, not RMSE. The manifest identifies
excluded games and hashes inputs. The last three commands print IPL
synthetic recovery, within-era refits and matched residual rates.
See [batting depth](docs/research/batting.md#does-the-quality-of-waiting-batters-predict-the-next-delivery).

### Batter progression across competitions

Requires only the six Cricsheet archives, no tracking annotations. The
loader uses match IDs rather than team/date keys because international
teams can play more than once in a day. See [Cricsheet's format](https://cricsheet.org/format/json/).

```sh
python -m unittest test_progression
for league in ipl bbl psl cpl sma t20s_male; do
  python progression_study.py --league "$league" --out crease-results
done
python crease_pairs.py
python crease_compare.py
python progression_recovery.py
```

Each league gets a fresh subdirectory containing match sums, metrics and
input hashes. The last three commands print the cross-match pair check,
overlap-weighted sensitivity analysis and IPL signal recovery (seed 42).
`watched` means legal attempts at the non-striker's end, not tracked
attention or elapsed time. `other` adds runs and watched; `full` also
adds faced. `curve` replaces log faced and its zero indicator with a
shared spline. `player` also fits a batter-specific centered capped
slope, scaled by 0.25 before the common L2 penalty (C=0.1). The player
IDs and categorical dictionary are fitted on 2016-22 only. See the
[research notes](docs/research/batting.md#does-a-set-batter-score-faster-or-become-safer).

### In-play scoring study

Use the same local CSVs as the control study, `player_meta.csv` and
`ipl_json.zip`. The context follow-up needs only the latter two files.

```sh
python -m unittest test_live
python live_study.py
python live_context_check.py
python live_recovery.py
```

The first study writes match-level loss sums, metrics and SHA-256 hashes
to a fresh `live-results/` or `--out` directory. The `complete_legal`
diagnostic explicitly uses current tags and is not deployable. The final
two commands print annual JSON lines; pool with delivery counts `n`.
The negative control permutes category names within matches (seed 42),
not time. Synthetic labels use seed 77. Rows with no prior training season
are excluded from outcome model fitting. See [research notes](docs/research/delivery.md#can-we-predict-what-a-bowler-will-deliver-next)
for the earlier next-delivery experiment.

### In-play sequence study

Use the same two local CSVs as the control study and the IPL archive.
No current-ball label, outcome or future delivery is a feature.

```sh
python sequence_study.py
python order_check.py
python same_bowler_check.py
```

The first command creates `sequence-results/` (or specify a fresh `--out`)
with match-level loss sums, metrics and input hashes. It fits the vocabulary
and models on earlier seasons only. Label history spans over changes.
All variants use L2 multinomial regression with C=0.1 except the pooled
add-one baseline. The two diagnostic commands print JSON: shuffled lag
order and synthetic length recovery (seeds 42 and 43), then a same-bowler
test restriction with training unchanged. Weight yearly means by target
counts, not by match count. Neither check requires external services.

### Model studies

Run only the sections needed. Each study writes its own local results.

**First-innings wicket values.** Run after the core backtest and holdout.
`resource_check.py` reads the annual tables saved in `resource-results/`.
The final command reports synthetic batter errors only, not IPL results.

```sh
python resource_study.py --fixture example.json
python resource_study.py
python resource_check.py
python resource_recovery.py
```

**Franchise strength and market comparison.** Requires the core backtest.
The last three commands use historical Kalshi data, not live orders.

```sh
python strength_study.py
python market_fetch.py
python market_study.py
python market_uncertainty.py
```

**Squad projections.** Requires `strength_study.py`. The source is
[iplt20players.com](https://iplt20players.com/data), IPL auction dataset
2018-2027, [version 1](https://doi.org/10.5281/zenodo.25362035), CC BY 4.0.

```sh
base=https://raw.githubusercontent.com/iplt20players/ipl-auction-dataset/main
curl -fsSL "$base/players.csv" -o auction_players.csv
curl -fsSL "$base/player_seasons.csv" -o auction_player_seasons.csv
python squad_study.py
```

**Simulation, venues and player interactions.** The simulator requires
five additional Cricsheet archives. The matchup and delivery studies
need the player metadata file from the test setup.

```sh
for league in sma bbl psl cpl t20s_male; do
  python data.py download "${league}_json.zip" --league "$league"
done
python simulate.py --out chase-results
python venue_study.py
python matchup_study.py
python delivery_study.py
```

**Cross-league lineup model.** Requires all six Cricsheet archives and
the core post-toss backtest and holdout files. The final command uses
synthetic outcomes only; keep these separate from the historical results.

```sh
python lineup_study.py --fixture example.json
python lineup_study.py --out lineup-results
python lineup_recovery.py
```

**Direct innings models.** Requires `backtest/`, `holdout/` and
`chase-results/`. The last command is a separate innings-break diagnostic.

```sh
python innings_study.py
python target_check.py
```

## Reading the results

In match-level prediction rows, `y=1` means the first listed team won.
`through` is the last day of historical updates, not a verified timestamp
for the team announcement. Never compare forecasts taken at different
stages as if they used the same information.

The legacy key `transfer` means different things by experiment:

| Output | Meaning of `transfer` |
| --- | --- |
| `chase-results` | Cross-league simulator without chase adjustment |
| `venue-results`, `matchup-results` | Chase simulator control |
| `innings-results` | Frozen post-toss boosted trees |
| `innings-results/target-check.json` | Score-only innings-break control |

`log_loss_difference_vs_transfer` always subtracts that experiment's
control from the model being scored. Negative differences favor the model.
