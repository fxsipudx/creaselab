# In-play protocol v1

Written before the first scoreboard replay. IPL history through 2026 is
development evidence, including all feature choices. No historical result
promotes B. Freeze both versions before the first prospective IPL game;
evaluate the next two complete IPL seasons once, without optional stopping.
Other leagues are separate operational pilots, never pooled into that test.

**One comparison.** Each eligible match contributes the mean natural log
loss across reached checkpoints. Average those means equally across matches.
Compare B minus A on exactly the same observations. B passes only if the
difference is at most -0.005 nats per match and the upper endpoint of a
two-sided 95% paired bootstrap percentile interval is below zero. Resample
whole match IDs within each season 10,000 times, seed 42. Report checkpoint
scores only descriptively. Bootstrap uncertainty does not cover dependence
between matches or future seasons.

**Eligibility.** Forecast the first batting team's eventual win, including
official tiebreak winners. First and second innings: immediately after legal
balls 36, 60 and 90. Also forecast at the innings break, even after an early
all-out. No forecast after a decided chase. Never require another delivery
after a checkpoint or a full-length match. Keep earlier forecasts after a
reduction, abandonment or early finish. Report no-results and unresolved ties
but do not assign them artificial binary labels. Never silently discard a
missing paired prediction: report missed fixtures/checkpoints against the
schedule and replay, and withhold a pass if the prospective panel is incomplete.

**Models.** Use the same standardized L2 logistic regression (C=0.1),
training rows, year cutoffs and nonlinear scoreboard features in both.
Use expected runs remaining by legal balls and wickets, score relative
to par, target pressure and checkpoint interactions. Fit each competition
separately with all completed prior calendar years, including for resource
tables used to reconstruct historical training features. No team/player
identifiers in A. B may add only pre-existing pregame phase-specific
batting/bowling ratings and current batters' own runs and balls faced;
freeze the exact columns before prospective collection. If a player is
unknown use a neutral prior, not a new eligibility filter.

**Historical limitations.** Cricsheet may store only the final revised
target and innings length. Never backfill these or the result method into
earlier features. Use nominal 120 balls and first total plus one in replay,
flag adjusted games for audit, and label this a proxy, not an exact live
reconstruction. In live use record the announced target and length at issue.
Do not backfill a missed live forecast from historical data.

## Operator guide

Install the repository requirements. From the repository root, use a
local JSON request, e.g. the following **illustrative** innings break.
Replace all values with the actual fixture, observation time and public
source. Do not put credentials in the source. `start` and `cutoff` must
include time zones. `limit` is the current innings allocation in legal
balls, not balls remaining. `target` is runs to win.

```json
{
  "teams": ["Chennai Super Kings", "Mumbai Indians"],
  "start": "2027-04-01T14:00:00Z",
  "cutoff": "2027-04-01T15:45:00Z",
  "source": "official scoreboard reference",
  "state": {"first":"Mumbai Indians","point":"break","score":0,
            "wickets":0,"target":181,"limit":120}
}
```

```sh
python ledger.py ipl MATCH_ID issue request.json
python ledger.py ipl MATCH_ID settle "Mumbai Indians" "official result reference"
```

Use a stable unique ID per league. Issue immediately at observation;
settle separately only after the official result, using `void` if
undecided. For `first6`, `first10`, `first15` set `target` to null.
For `chase6`, `chase10`, `chase15` use chase runs and wickets. `p` is
always for the named output `team`. A null `state` issues a separate
pre-match 50/50 control for the first listed team; add top-level `venue`
and canonical franchise names for IPL pre-toss trees. Pre-match is not
part of the primary comparison. Use a current local `<league>_json.zip`
for model forecasts. Supported codes: ipl, bbl, cpl, psl, sma.

The single-operator CLI exclusively creates each issue and result under
`ledger/LEAGUE/MATCH_ID/`. Settlement references forecast file hashes.
Review and push each issue to a public remote **before play or before
the next event**. Retain external push/CI receipt times, not just editable
Git author dates. Only then publish settlement. No automatic publication,
live feed or independent event-time verification is provided. A delayed
entry is not prospective evidence. Local files alone are not tamper-proof.
Do dry runs with `--root sandbox-results` before the league argument.

## Development replay

`python scoreboard.py --league ipl` writes to a new directory under
`scoreboard-results` (change with `--out`). The resource table learns
from earlier complete standard matches; the classifier includes all
decided reached states, including adjusted games. `compare(a,b)` checks
matched panels and computes the numeric rule, not schedule completeness.

2018-26 separate replays: IPL 601 decided matches, 0.543724; BBL 457,
0.522132; PSL 308, 0.529321; CPL 296, 0.547762; SMAT 741, 0.464172.
IPL retained 14 unscored checkpoints and seven method-adjusted matches.
On the original 520 eligible 2018-25 innings breaks only, A scored
0.58370 vs 0.57653 for rolling par. This is not evidence of superiority.
The pooled score includes later states and is not comparable to break-only
or pre-match scores. No Model B result or prospective pass is claimed.
