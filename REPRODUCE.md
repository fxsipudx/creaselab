# Reproducing CreaseLab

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
