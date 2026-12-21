# Does a batter's response to high pace transfer to other bowlers?

**Research only.** Bowler speed mix repeats; batter response is uncertain.
No forecast improvement, market edge, or operational data feed established.
Do not change the winner model or issue live matchup recommendations.

## Why investigate this rather than another head-to-head feature?

CreaseLab's earlier player interactions combined outcome profiles, and
its shot study used categorical zones and control. Neither directly
measured speed. Only 16.6% of the earlier matchup sample had 12 prior
same-phase balls for the exact pair. Pooling exposure across opponents
could help if the response to a physical delivery attribute repeats.

- [Kerruish et al., European Journal of Sport Science (2025)](https://doi.org/10.1002/ejsc.12296)
  studied 23,084 spin deliveries by bowler type, variation and batting
  hand. The distinction between a bowler's label and what they actually
  deliver matters. This is not validation of a pre-ball speed forecast.
- [CricViz's methodology](https://cricviz.com/cricviz-develops-new-batting-and-bowling-metrics-for-the-world-cup/)
  evaluates similar historic deliveries by speed, swing, line and length.
  That describes the ball after release. Before release one must average
  over plausible deliveries. No public incremental IPL benchmark there.
- [ESPN analysis](https://www.espn.com/cricket/story/_/id/48727481/why-vaibhav-sooryavanshi-head-shoulders-rest-t20-batter)
  compares a batter across pace, bounce and release conditions. Useful
  evidence these measurements exist, not a transferable data license or
  a test of predictive persistence across players.

## Data and limits

Run `python tracking_audit.py` with local `ipl_json.zip` and network access.
Reads [HawkeyeStats at 0310d86](https://github.com/alittlefitness/HawkeyeStats/tree/0310d869d2eb8ec61f15b748ea6b65ea4fa49d53)
in memory. No raw data redistributed; GitHub did not report a license.
Check upstream rights before any commercial use. The
[2024 scraper repository](https://github.com/AgentRatz/hawkeye-data-scraper/tree/ac51034966ccec806e06e538056483f5d8751474)
contains match keys but not the promised full tracking CSVs at that
revision. [CricViz feeds](https://cricviz.com/data-feeds/) list ball-by-ball,
not guaranteed raw trajectory, availability times or reuse rights.

149,424 rows in 628 matches, including extra innings. Speed -1 on 8,894.
623 unique two-innings run-sequence matches to Cricsheet (2012-2021);
608 also agree on batter runs and one-to-one player mapping within each
match. This join is retrospective, not a live key. 136,318 regulation
attempts at 60-165 km/h; 135,267 also pass broad coordinate checks
(metres: absolute pitch X <=2, pitch Y -2 to 20, absolute stump X <=3,
stump Y -1 to 4). These are plausibility filters, not sensor validation.
No release coordinates or measured swing/seam in this file. Stump
positions can be projected; field coordinates are shot outcomes.

## Exploratory split

Compare 2012-16 with 2017-21. Of 88,972 legal seam deliveries retained,
14,482 reached 140 km/h. Pearson correlations; descriptive 95% player
bootstrap percentiles, 5,000 draws seed 42. No parameter search.

| Quantity | Players | r | Interval |
| --- | ---: | ---: | ---: |
| Bowler share at 140+ km/h, >=100 legal seam balls each period | 37 | .801 | [.594,.942] |
| Batter relative scoring, >=30 at each speed tier per period | 37 | .315 | [-.067,.591] |
| Same measure on restricted cohort, all opponents | 33 | .328 | [-.075,.605] |
| Restricted cohort, later opponents not faced before 2017 | 33 | .354 | [-.070,.643] |

Subtract mean batter runs for the same year, innings, phase (1-6, 7-15,
16-20) and speed tier, then difference a batter's high and lower pace
residuals. The last two rows are post-hoc; exclude pairs seen in any
earlier IPL regulation match, not repeat meetings within the later era.
Contemporaneous means and measured current speed are diagnostics only.
Long-career selection, tracking missingness, length, opponent quality,
shared games, tactical selection and score pressure remain uncontrolled.

## Historical feasibility check

This is a retrospective check on the already examined archive, not the
fresh validation proposed below. Freeze the following comparison before
scoring. Use 2013 onward for fitting and score 2017-21 one year at a
time. Only prior calendar years supply speed profiles. Fit the existing
six-class delivery regression on all earlier eligible balls; evaluate
every attempt in first IPL meetings with a bowler having at least 30
previous tracked legal seam balls, including untracked matches, debut
batters and illegal attempts. No current speed, current tracking
availability or future pair encounter can select these rows.

Add pre-ball log balls faced, historical exposure, speed mix and batter
response main effects to the existing context + ability + style + pair
baseline. Estimate response as the difference in off-bat runs per ball
relative to year/innings/phase/speed peers, shrinking each tier by 60
balls. Smooth bowler share at 140+ km/h by 60 balls toward the pooled
prior. Test one product: response times predicted fast share. Control:
shuffle response in the product only, within year and exposure bands
(0, 1-29, 30-99, 100+ high-speed deliveries), seed 42.

Primary metric: average six-class log loss within match then across
matches. Require lower loss than both controls with both upper 95%
paired endpoints below zero, resampling matches within years 10,000
times (seed 42). No threshold search or live promotion.

### Result: do not advance

Run `python pace_study.py` after the core data setup in
[REPRODUCE.md](REPRODUCE.md). Requires network access to the pinned
tracking CSV. Use `--out` for a fresh directory. The manifest, match
losses and report are local; raw tracking data is not redistributed.

| 2017-21, 299 matches, 12,222 first-meeting attempts | Log loss |
| --- | ---: |
| Context, abilities, exposure and main effects | 1.415246 |
| Plus pace interaction | 1.415158 |
| Plus shuffled interaction instead | 1.415081 |

9,326 attempts involved a batter with prior tracked 140+ exposure.
Interaction minus baseline was -0.000088 (95% interval -0.000578 to
+0.000334); interaction minus shuffled was +0.000078 (-0.000446 to
+0.000562). It beat baseline in three of five seasons. Neither comparison
passed. One shuffle is a diagnostic, not a permutation significance test.
The static style snapshot is retrospective. These results concern a
single interaction given known striker and bowler, not the value of
all tracking features or a winner model.

## Decision

Stop here. Revisit only with modern, authorized tracking and an independent
evaluation period. Do not tune the threshold on this sample.
