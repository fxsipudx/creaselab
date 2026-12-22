# Two-sided chase planner

Exploratory, read-only statistics for regulation T20 chases
at completed overs 6 through 19. This is not an optimized win policy.
It cannot issue forecasts or modify the ledger. It does not infer which
players are fit or whether a Surge has been called.

## Supported profiles

Choose `league` and the local fixture `date`. The planner returns the
rules version and rejects dates outside the following season windows.
These are not fixture calendars. Historical cutoffs are separate from
the supported season and from the annual scoreboard artifact year.

| League | Window (inclusive) | Opening overs | Evidence since |
| --- | --- | ---: | --- |
| `ipl` IPL 2026 | 2026-03-28 to 2026-05-31 | 6 | 2023-03-31 |
| `ipl` IPL 2018 replay | 2018-04-07 to 2018-05-27 | 6 | 2008-04-18 |
| `bbl` BBL 16 | 2026-12-12 to 2027-01-26 | 4 | 2020-12-10 |
| `psl` PSL 11 | 2026-03-26 to 2026-05-03 | 6 | 2023-02-13 |
| `cpl` CPL 2026 | 2026-08-07 to 2026-09-20 | 6 | 2025-08-14 |
| `sma` SMAT 2026/27 | 2026-11-14 to 2026-12-06 | 6 | 2024-11-23 |

All profiles assume a maximum of four overs per bowler and no consecutive
overs. Only BBL includes the floating Power Surge. A January BBL fixture
still requires an approved 2027 artifact. No 2027 IPL rules are assumed.
These profiles implement only the constraints used by this chase planner,
not complete competition laws, substitution decisions or automatic timers.

References: [IPL playing conditions](https://www.iplt20.com/playing-conditions),
[PSL 11 conditions](https://www.pcb.com.pk/downloads/Playing%20Conditions%20PSL%2011%202026.pdf),
[PSL team nomination](https://www.pcb.com.pk/press-release-detail/update-on-hbl-psl-11-playing-conditions.html),
[CPL 2025 change](https://wp.cplt20.com/news/cpl-to-adopt-icc-t20-international-playing-conditions/),
[CPL fixtures](https://www.cplt20.com/news/16839),
[SMAT schedule](https://www.bcci.tv/news/article/big-names-bigger-challenges-intense-action-smat-2026-27-is-here)
and [SMAT Impact Player removal](https://www.cricbuzz.com/cricket-news/132021/bcci-does-away-with-impact-player-rule-in-smat-cricbuzzcom).
The PSL history window is a recency choice, not a claim of identical
rules. SMAT uses the common T20 rotation assumptions and archive-observed
Powerplay; confirm match-specific restrictions with the on-field officials.

## Example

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
over (including an announced next over). For all other profiles use `none`. Supply
`penalty_outside` as the observed outside-circle cap **before** applying
Surge restrictions: 5 normally, 2 after BBL 16 timer expiry, 4 for a
confirmed four-outside restriction in the other leagues, null if
unknown. Assume it persists until updated. Check current regulations
and signals; no timer or weather is simulated. See Cricket Australia on
[BBL 16 roles and Surge](https://www.cricket.com.au/news/4588261) and
[over-rate restrictions](https://www.cricket.com.au/news/4568917).

## Bowling resources in either innings

At an active break after 6-19 completed overs, run the quota check
without a model, forecast, or archive:

```sh
python -S bowling_allocation.py docs/research/ipl-2018-allocation.json
```

Use `league`, `date`, `limit`, `completed`, `overs`, `eligible` and
optional `strike` and `cannot_bowl` as above. `reserve` optionally fixes
one or more **later** overs 16-20 to named bowlers. Omit it to see
unconstrained options. This standalone calculation assumes the innings
is active and lasts the full 20 overs, with the same eligible pool and
one bowler per future over. It does not simulate a chase, interruption,
injury, substitution or change of fielding restrictions.

`choices` includes each currently legal starter. Zero completions means
the choice strands the rotation or violates the requested finish.
`feasible_next` retains only starters with a full witness `sequence`
beginning at the next over. `death_options_after` lists each bowler's
possible exact sets of remaining death overs *after* that choice;
`[[]]` means no further death over is possible. The analogous `strike`
tier sets refer to the supplied group collectively. Individual options
are not necessarily compatible: use `reserve` to check them together.
The chase planner exposes unrestricted counts in `bowling.allocation`;
the conditional over report exposes them in `allocation` without tiers.

### SRH 70/2 after nine overs against CSK, IPL final 2018

The [input](research/ipl-2018-allocation.json) uses only the first nine
overs of Cricsheet match 1136620, restricting the assumed pool to the
six bowlers already seen. Jadeja bowled the ninth and cannot start the
tenth. The proposed Bravo/Ngidi alternating finish is hypothetical.

| Over 10 | Quota left after | All legal completions | Bravo 16/18/20, Ngidi 17/19 |
| --- | ---: | ---: | ---: |
| Bravo | 2 | 1,918,284 | 0 |
| Chahar | 0 | 629,904 | 48 |
| Karn Sharma | 2 | 1,918,284 | 144 |
| Ngidi | 1 | 1,289,088 | 0 |
| Thakur | 2 | 1,918,284 | 144 |

The engine counts each named sequence once. It groups equivalent
remaining quotas, last-over blocks, tracked membership and reserved
slots, multiplying each continuation by its number of interchangeable
choices. The counts describe flexibility, not captain probabilities,
expected runs or action quality. More sequences need not be better.

## Historical evidence

The reference path requires the local league Cricsheet ZIP (`--archive` overrides
both descriptive evidence and the optional selection model). Wrong-event
archives are rejected. `prior_archive_matches_by_season` counts records
in the date range before state filters; `matched_by_season` counts the
actual statistical sample. `missing_calendar_years` flags empty years
before the fixture year, not missing games within a year. The local SMAT
archive lacks 2025/26, so its 2026 replay artifact is not a current
production pin. Do not fill gaps with data from other competitions.
One prior match contributes at most one next over. Use only games ending
before the fixture date, within the profile history period, with a 20-over
target and no recorded result method. These are broad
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
  count with one more wicket or a one-run score change. When one more
  run wins, `extra_run_chaser_pp` is the incremental gain from the
  current chase probability to certain victory: `100 * defending`, not
  the current chase probability itself. If nine wickets are down at
  level scores (`target - score == 1`), another wicket without a run
  ends regulation in a tie. The tiebreak value is outside this win
  estimate, so `extra_wicket_defender_pp` and `local_runs_per_wicket`
  are null and `extra_wicket_result` is `"regulation_tie"`; that key is
  emitted only at this boundary. With more than one run required, a
  tenth wicket is a defending win; with eight or fewer down it is only
  a state change. The local ratio divides the defender's
  percentage-point wicket gain by its one-run saving gain. It is not a
  causal price, an exact run equivalent, or a forecast for a particular
  bowler. The two sides' probabilities sum to one. No interpolation is
  made between checkpoints.

## Optional descriptive selection forecast

On the reference path, with pinned Python dependencies and the appropriate Cricsheet archive,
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

## Dated portable path

Build **one bundle per fixture day** offline. The fitted 17 selection
coefficients and scaler use previous calendar years. Phase, over, pair
counts and the per-over chase index include earlier completed days only.
The year-gap guard requires review and `--allow-year-gap` when applicable.
The archive fingerprint covers the whole input ZIP, not just eligible
matches. Use an independently trusted SHA-256 for each file, never a
digest read back from an untrusted download.

```sh
python compile_tactics.py bbl 2026-12-21 bbl-day.json
python -S tactics.py situation.json --artifact "$ARTIFACT" --artifact-hash "$PIN" \
  --bundle bbl-day.json --bundle-hash "$TACTICAL_PIN" --prefix observed.json
```

Omit `--prefix` for evidence and rotation planning alone. The portable
path never reads a ZIP, fits models or imports third-party packages.
Verified loading checks the league, day, version, source hashes, training
and history cutoffs; no fallback on failure. Keep a verified bundle in
memory for repeated requests. Recompile after source changes. The
precomputed tables don't add new player effects or solve selection bias.

IPL 2018 (April 7 to May 27) is an additional **replay-only** profile,
using earlier IPL observations since 2008, no Impact Player or Surge,
and a normal five-outside field. Do not use the 2026 cohort for 2018.
Reproduce the historical checks with the archives and per-league
`over-results` from [NEXT_OVER](../NEXT_OVER.md):

```sh
python verify_tactics.py
python compile_tactics.py ipl 2018-05-27 ipl-final-tactics.json
python -S benchmark_tactics.py ipl-final-tactics.json "$FINAL_TACTICAL_PIN"
```

The check uses the first fixture day of each current profile, both
innings for selection and each available chase at 10 overs for evidence.
Benchmark setup reads the 2018 final for a representative prefix outside
the timed region. Timings exclude network, input parsing, rotation and UI.
