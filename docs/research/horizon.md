# How long does what we know stay useful?

Written 22 December 2026, before any result here was seen. The question came from the
fourth outside review. We ask it for the live warnings: what can be warned about, and how
many balls ahead?

**Data.** IPL 2010-26, full matches, every over end from 1 to 18 where the innings went on.
Player ratings from before 1 January of that season. All these seasons have been studied
before, so a pass is a lead worth building on, not a final proof.

**Ladder.** Each step adds to the one before.

| Step | Adds |
| --- | --- |
| A scoreboard | over, score, wickets, target, scoring level, last over |
| B batting state | balls faced by each man, time since a wicket, an empty end |
| C batters | the two batters' ratings |
| D expected bowler | ratings averaged over the captain's likely choices |
| D2 named bowler | the bowler who starts the next over |
| E what is left | batters to come, and the bowling overs left |
| F today | runs and wickets so far against what the ball model expected of these players |

**How far.** Runs and wickets in the next 1, 6, 12 and 24 legal balls, and in the rest of the
innings; and who wins. An innings that ends early counts with what it made. Nothing is dropped.

**Models.** Ridge for runs, logistic for yes or no, fitted on earlier seasons only (first
training season 2012), judged on 2018-26. Small trees are shown beside as a check.

**Main measure.** Each step's change in squared error (runs) or log loss (wicket, win), equal
weight to each match, 95% interval over whole matches. **A step counts at a distance only
if** its interval is below 0. With about 30 looks one or two will pass by luck, so a lone
pass means little; a pattern over neighbouring distances means more.

**Today's conditions (step F), a harder test.** Give each match the "today" numbers of
another match in the same season group with a similar over, score and wickets. If
real numbers do not beat borrowed ones with an interval below 0, F has learned nothing about today.
Also: does a surprise against pace, or spin, carry on for that kind only?

**Warnings.** At each over end, with all steps: a wicket in the next over; 2 or more in the next
12 balls; 15 or more in the next over; 25 or more in the next 12 balls. **An event may be used for
warnings if** it beats step A with an interval below 0, and in the most worried tenth of moments said and
happened differ by 5 points or less. How often that tenth happens against usual is reported.

## Changed after the first run

The first table gave the scoreboard step too little: not the runs still needed in a chase, nor that
fewer than 12 or 24 balls were left. That flattered the later steps. Both were added, with the
live win curve (fitted on earlier years), and everything was run again. This was done after seeing
the first results, and makes every later step harder to pass. It mattered: "today" had seemed to improve
the rest of the innings by 5.5 [2.3, 8.7] in squared error, and that went to 0.04 [-1.4, 1.5].

Checked separately from the scripts below: all 136,400 run and wicket outcomes for 6, 12 and 24 balls and
runs for the rest of the innings against the raw files (0 wrong), the inputs (0 of 60 moved when later balls were spoiled), and
the main numbers with other code.

## Results: 592 matches, 20,887 over ends, 2018-26

Change in error against the step before, as a share of the scoreboard's error. **Bold: interval below 0.**

| Runs in the next | 1 ball | 6 | 12 | 24 | Rest of innings |
| --- | --- | --- | --- | --- | --- |
| B batting state | -0.05% | **-0.32%** | **-0.21%** | -0.15% | +0.13% |
| C batters | **-0.20%** | **-0.47%** | **-0.62%** | **-0.62%** | +0.13% |
| D expected bowler | -0.07% | **-0.22%** | **-0.16%** | **-0.24%** | -0.21% |
| D2 named bowler | **-0.13%** | **-0.93%** | **-0.27%** | **-0.12%** | +0.01% |
| E what is left | +0.06% | 0.00% | +0.02% | +0.14% | +0.54% |
| F today | -0.03% | **-0.25%** | **-0.29%** | **-0.37%** | -0.01% |
| **All against scoreboard** | **-0.42%** | **-2.19%** | **-1.53%** | **-1.35%** | +0.59% |

| All against scoreboard | 1 ball | 6 | 12 | 24 | Who wins |
| --- | --- | --- | --- | --- | --- |
| Any wicket | +0.20% | **-0.43%** | **-0.60%** | **-0.77%** | |
| Log loss | | | | | +1.23%, worse |

- **What we know about players helps for 1 to 24 balls, and is not seen after that.** Best at one over.
- Wickets: only the batters' ratings help. The bowler's do not.
- For the winner, adding all of this makes the forecast worse than the scoreboard alone. In chases it is
  2.7% worse. Small trees say the same.
- What is left (batters to come, overs in hand) never helped runs at any distance.
- Wickets in the rest of the innings: no step helped.

**Today's conditions: not shown.** Real numbers beat borrowed ones at 6 balls, by a hair
(-0.022 [-0.041, -0.002]), but not at 12, 24, the rest or the winner. With the model also trained on
borrowed numbers it is the reverse: 12 and 24 pass, 6 does not. About three quarters of the
6-ball gain comes from any match of that season, so it is mostly the season's scoring level.
**One lead:** a surprise against spin carries on against spin more than against pace: 0.15 [0.01, 0.30]. Not so
for pace. One of many looks.

**Warnings, before the bowler is named.** Average of logistic and small trees.

| Event | Usual | Most worried tenth: said, happened | Beats scoreboard | Rule | 2024-26: said, happened |
| --- | --- | --- | --- | --- | --- |
| Wicket, next over | 27% | 45%, 43% | yes | **pass** | 46%, 43% |
| 15 or more, next over | 13% | 31%, 28% | yes | **pass** | 36%, 29% |
| 2 or more wickets, 12 balls | 12% | 34%, 31% | no | fail | 35%, 33% |
| 25 or more, 12 balls | 18% | 47%, 43% | no | fail | 52%, 45% |

- The wicket warning passes in first innings, not in chases.
- The big-over warning passes the written rule but has been 6 points too sure since 2024, and a logistic
  model alone fails it. Not to be shown with a percentage as it stands.
- Most of the skill is the clock: 70% of the wicket warnings come after overs 16, 17 or 18. Using the over number alone the
  worried tenth is already 40%.
- Comparing moments at the same stage is where it adds something: a wicket followed 33% of the time in the top
  fifth and 21% in the bottom fifth; 15 or more, 21% and 5%.

**What follows.** Build warnings about the next over, worded against what is usual at that stage. Do not
put player ratings into the win chance. No planner beyond about four overs on this evidence.

**Also found.** The Futures panel counted three overs as "the next two" after over 17 (1,719 moments, 4%). Fixed in
`futures.py`. Its practice scores were made with the fault and need a rerun. Its exam is unopened.
