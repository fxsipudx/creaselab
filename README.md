# CreaseLab

CreaseLab is a Python toolkit for IPL win probabilities before and during
a match. It replays [Cricsheet](https://cricsheet.org/) ball-by-ball records
using models fitted on earlier seasons. Live issuance is manual, with
an optional Sportmonks checkpoint preview.

| Task | Start here |
| --- | --- |
| Verify published results without downloads | `python verify_evidence.py` |
| Forecast a fixture | [Setup and example](#try-a-forecast) |
| Replay or log a forecast | [Frozen v1 protocol](INPLAY.md) |
| Compile and verify annual in-play forecasts | [Scoreboard artifacts](docs/artifacts.md) |
| Pair a checkpoint with a binary exchange book | [Manual benchmark pilot](docs/benchmark-pilot.md) |
| Preview a live fixture and timestamp commitments | [Feed and receipts](docs/receipts.md) |
| Compare batting and bowling responses during a chase | [Two-sided tactical planner](docs/tactics.md) |
| Inspect experimental ball-by-ball curves | [Curve CLI and limitations](SCOREBOARD_V2.md) |
| Find a study or rerun it | [Research index](RESEARCH.md) and [reproduction guide](REPRODUCE.md) |

## What held up?

On the 2018-2025 backtest, no pre-match model reliably beat a constant
50/50 forecast. Once the first innings ended, a simple model using the
score relative to recent IPL totals picked **362 of 520 winners**.
That is an innings-break result, not pre-match accuracy.

| Information available | Model | Matches | Log loss |
| --- | --- | ---: | ---: |
| No match information | 50/50 | 528 | 0.69315 |
| Before toss | Boosted trees | 528 | 0.69192 |
| After toss | Adjusted player ratings | 528 | 0.69525 |
| Innings break | First score relative to recent average | 520 | 0.57653 |

Lower log loss is better. The small pre-toss improvement was within
sampling uncertainty. The innings-break comparison excludes shortened
or revised targets. The 2018-2025 seasons have been reused for model
development, and 2026 has already been examined. Neither period is a
fresh test. These experiments do not establish a betting advantage.

## Manual live forecasts

The operational model is [scoreboard v1](scoreboard.py). It scored
0.54372 match-weighted log loss across seven checkpoints in 601 decided
IPL matches (2018-26). This is a different evaluation from the table
above. The [ledger](ledger.py) records forecasts and settlements separately.
A 50/50 BBL control tests publication, not IPL model performance.
The experimental v2 curve undercovered remaining runs and is not deployed.

## Verify the results offline

Run `python verify_evidence.py` with Python 3.11. No downloads, third-party
packages or model training are needed. The checker validates file hashes
and recomputes [the headline scores](evidence/metrics.json) from
[match predictions](evidence/winners.csv) and
[remaining-run forecasts](evidence/remaining.csv). This checks arithmetic,
not historical lineup availability or prospective performance.

## Try a forecast

From the repository root, with Python 3.11:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python data.py download ipl_json.zip
python forecast.py predict --fixture example.json
```

The example replays Delhi Capitals vs Rajasthan Royals on April 16, 2025.
The CLI returns probabilities for both teams, the latest date used for
ratings, and any players with no prior rating. Omit `xi`, `toss` and
`decision` for a pre-toss forecast.

## Explore the evidence

[Core ratings](cricket.py), [forecasting](forecast.py) and
[scoring](metrics.py) are the starting points for reading the code.

The evidence includes derived results based on [Cricsheet](https://cricsheet.org/)
data. Raw archives, third-party snapshots and market quotes are not
distributed here. Historical starting lineups are reconstructed from
scorecards, not independently timestamped announcements.

## License

Copyright (c) 2026 Shubham Jena. CreaseLab's original source code is
licensed under the [GNU Affero General Public License, version 3 only](LICENSE)
(`AGPL-3.0-only`).

Commercial use is allowed. If you modify CreaseLab and let users interact
with your modified version over a network, you must prominently offer those
users access to its corresponding source code at no charge (section 13).

Third-party data remains subject to its [own terms and attribution
requirements](REPRODUCE.md).
