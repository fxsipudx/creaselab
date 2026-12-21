# Two-sided chase planner

Exploratory, read-only statistics for regulation BBL 16 and IPL 2026 chases
at completed overs 6 through 19. This is not an optimized win policy.
It cannot issue forecasts or modify the ledger. It does not infer which
players are fit or whether a Surge has been called.

Example `situation.json` (synthetic player identifiers):

```json
{
  "league":"bbl", "date":"2026-12-21", "limit":120,
  "completed":10, "score":85, "wickets":4, "target":150,
  "eligible":["A","B","C","D","E"], "strike":["A","B"],
  "cannot_bowl":["designated-batter","designated-fielder"],
  "overs":[["A"],["B"],["C"],["D"],["E"],["B"],["C"],["D"],["E"],["A"]],
  "surge":"unused", "penalty_outside":5
}
```

```sh
python -S tactics.py situation.json --artifact "$ARTIFACT" --artifact-hash "$PIN"
```

Use the local fixture date and an approved artifact for the same year;
avoid local/UTC cross-year cases. Only uninterrupted 120-ball chases
are supported. `eligible` is the operator-confirmed current bowling pool,
including unused options. Remove unavailable or substituted players.
`cannot_bowl` lists players prohibited throughout (including designated
participants); `strike` is the operator's tactical tier, not a fitted
wicket rate. Each observed over lists every bowler involved, once.
Split overs consume a quota slot for each; all are blocked next over.

For BBL supply `unused`, `unknown`, or the actual 1-based first Surge
over (including an announced next over). For IPL use `none`. Supply
`penalty_outside` as the observed outside-circle cap **before** applying
Surge restrictions: 5 normally, 2 after BBL 16 timer expiry, null if
unknown. Assume it persists until updated. Check current regulations
and signals; no timer or weather is simulated. See Cricket Australia on
[BBL 16 roles and Surge](https://www.cricket.com.au/news/4588261) and
[over-rate restrictions](https://www.cricket.com.au/news/4568917).

## Historical evidence

The CLI requires the local league Cricsheet ZIP (`--archive` to override).
One prior match contributes at most one next over. Use only games ending
before the fixture date, BBL since 10 December 2020 and IPL since 31 March
2023, with a 20-over target and no recorded result method. These are broad
rule eras, not identical conditions. Match the same completed over, within
one wicket and one run per over of the required rate. These bands are
descriptive choices, not fitted or validated cutoffs. No venue, batter,
bowler, penalty or team adjustment. Archive date filtering cannot verify
when a historical data correction was published.

Each chase must have started its next over. Count whether that over met
its own starting required pace, whether it did so without a dismissal,
and whether any wicket fell (including run-outs). Include short winning
or all-out overs; omit other partial overs. The Wilson 95% intervals are
approximate per-match sampling intervals, not uncertainty on causal
advantages. Zero support gives null, never zero probability. BBL Surge
splits use recorded batting powerplays; missing annotations are unknown.
For an unused Surge compare observed calls now and deferrals separately;
no assumption that the batting side selected timing at random. `not_started`
means a **later start was recorded**, not every deferral. Early finishes
may never record a Surge. `excluded_unknown_surge` shows outcomes omitted
by a known-status filter; do not assign them to either action.

Compare next-over pace with `eventual_chase_won` for the same sample.
The latter counts official chasing-team wins, including Super Over winners,
among resolved matches only. Unresolved results still inform over statistics.
Neither horizon identifies the effect of changing Surge timing.

The engine does not rank strokes, field placements or bowling changes by
win gain. Without an archive the Python planning API returns no historical
evidence, not fallback coaching advice.

## Interpretation

- Both teams see the same required-rate arithmetic and next-over scenarios.
  A positive singles cushion counts dots affordable if every other legal
  ball yields one run, with no extras or all-out. Pace is not a forecast.
- For each possible two-over Surge window from overs 11-12 to 19-20,
  the defending planner maximizes strike-tier coverage then breaks ties
  by earlier strike use. The batting planner looks for the lowest such
  coverage. Each scenario assumes the defense knows that window; this
  is not a sequential equilibrium. Recalculate after each observed over.
  Quota feasibility assumes play continues to 20, not that it will.
- All next choices preserving maximum coverage are shown. Earlier use
  can sacrifice death bowling; no forced ranking among tied choices.
  Unknown restrictions suppress coverage advice. No matchup effect,
  win uplift, or probability that a future over is reached is inferred.
- At overs 6/10/15 only, compare the frozen scoreboard at the same ball
  count with one more wicket or a one-run score change. The local ratio
  divides the defender's percentage-point wicket gain by its one-run
  saving gain. It is not a causal price, an exact run equivalent, or
  a forecast for a particular bowler. The two sides' probabilities sum
  to one. No interpolation is made between checkpoints.

## Optional descriptive selection forecast

With pinned Python dependencies and the appropriate Cricsheet archive,
omit `-S` and add `--prefix observed.json`. Supply an array of observed
chase overs, each an array of Cricsheet delivery dictionaries, with names
replaced by registry IDs throughout (`batter`, `non_striker`, `bowler`,
`wickets[].player_out`). Use the same IDs in the planner. No future
deliveries or unrecorded penalty adjustments. This refits the existing
[next-over model](../NEXT_OVER.md) on prior calendar years with histories
through earlier dates. This is not the warm scoreboard inference path.
The historical model retains its original coarse phases, previous-bowler
candidate set and `OTHER` for unseen choices. Its unmodified probabilities
are separate from the eligible planning pool; they do not value actions.
