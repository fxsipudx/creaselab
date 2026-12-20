# CreaseLab

**How much can you predict about an IPL match before the first ball?**

CreaseLab is a Python research project that tests cricket forecasts at
three points: before the toss, after the teams are announced, and at
the innings break. It uses ball-by-ball records from [Cricsheet](https://cricsheet.org/)
and evaluates each season using models fitted on earlier seasons.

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

The [in-play protocol and ledger guide](INPLAY.md) covers the seven
scoreboard checkpoints, annual replay and manual forecast publication.
These are development forecasts, not prospective evidence yet.
The [continuous research curve](SCOREBOARD_V2.md) is separate from the
v1 ledger. Its remaining-run ranges undercovered; v2 was not adopted.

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

- [Research notes](RESEARCH.md) cover the experiments, negative results,
  uncertainty intervals and limitations.
- [Reproduction guide](REPRODUCE.md) lists data sources, test setup,
  experiment dependencies and result keys.
- [Core ratings](cricket.py), [forecasting](forecast.py) and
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
