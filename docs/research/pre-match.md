# Pre-match ratings and timing

[Research index](../../RESEARCH.md) | [Reproduction guide](../../REPRODUCE.md)

Research question: do phase-specific, opponent-adjusted player ratings beat
team-level forecasts before the first ball? **Not reliably in this sample.**

## Results

Natural log loss, lower is better. The primary comparison is adjusted vs team
after the toss. No model was tuned on 2026 scores.

| Post-toss model | 2018-25 (528) | 2026 (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Elo | .71434 | .69346 |
| Team, venue exposure and toss | .69415 | .68265 |
| Player ratings without contextual adjustment | .69533 | .68071 |
| Adjusted player ratings | .69525 | .68068 |
| Adjusted without exposure decay | .69336 | .68740 |
| Adjusted with probability shrinkage | .69526 | .68208 |
| Gradient boosted trees | .69527 | .68715 |

The adjusted model picked 270/528 and 42/73 winners respectively. In earlier
seasons its log loss minus 50/50 was +.00210 (paired season bootstrap 95%
interval -.00780 to +.01096). Only eight seasons underpin this interval.
The holdout improvement over the raw variant was only .00003. Do not infer
that the adjustment works from one season. Pre-toss trees achieved .69192
and .68402; their development interval vs 50/50 also crossed zero.

Generate `backtest/` and `holdout/` for predictions, hashes and metrics.
Each prediction is for the first listed team. The 2026 season has now been
scored: subsequent comparisons on it are exploratory, not fresh validation.

## Run from this directory

Use Python 3.11 and follow the setup instructions in the README first.

```sh
python -m unittest -v
python data.py players ipl_json.zip > players.csv
python forecast.py predict --fixture example.json
python forecast.py validate --out replay-development
python forecast.py holdout --out replay-holdout
python data.py download updated.zip
python forecast.py predict --archive updated.zip --fixture example.json
```

Use a new output directory for each run. The example replays a past fixture.
For a new prediction supply the date, exact venue and canonical team names.
Omit `xi`, `toss` and `decision` for pre-toss. For post-toss supply eleven
distinct starting IDs per side, toss winner and `bat` or `field`. Use only
announced starters. Check `unrated` for unknown IDs; they receive zero
prior strength. Predictions are conditional on a decided match.

## Source and timing

[Cricsheet](https://cricsheet.org/downloads/ipl_json.zip), JSON 1.3.0, 1,243
matches from 2008 through May 31, 2026. The original snapshot hash is in
the reproduction guide. The live URL changes; preserve the ZIP for exact replay.
Credit Cricsheet and check its current attribution and redistribution terms
before publishing. Coverage refers only to matches in the archive.

The archive is retrospective, not a timestamped feed. Starting XIs are proxies:
remove incoming match replacements (including Super Over substitutions),
discard scorecard order and require exactly eleven IDs. No substitute identity
or participation flag is passed to the model. Compare with archived toss
sheets before claiming live equivalence. Pre-toss uses the last starting XI.
Super Over winners count, but those deliveries do not update skills. Official
rain-adjusted winners count. Nine undecided records are unscored; their
observed play can update future ratings. Updates wait until after the last
match date, including for doubleheaders and overnight games.

## Method and limits

Fit coefficients and scaling on earlier seasons only. Update ratings daily.
For each delivery use total runs less five per bowler-credited wicket. Estimate
expected value from phase, venue, season, innings and wickets; adjust for
opponent skill and shrink separate batting and bowling residuals with 100
prior deliveries. Exposure halves annually. These are heuristic assumptions,
not posterior uncertainty estimates. The cumulative variant retains exposure
but uses the same evolving opponent estimates. For calibration, estimate
shrinkage toward 50/50 on earlier out-of-season forecasts from 2013 onward.

The core model does not use externally verified toss times, player styles,
market odds, weather or full Bayesian posterior sampling. The evidence does
not justify treating these probabilities as a proven commercial edge.
Next test: freeze the code, archive hash and primary model before the next
season. Timestamp every input and forecast before play, retain all misses,
then score against official results and identical-cutoff baselines.
