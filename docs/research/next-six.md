# The next six balls: runs and wickets together, updated after every ball

Written on 23 December 2026, before any table or model was made.

**Question.** At any moment in an innings: how many runs, and does a wicket fall, in the next six legal balls (or fewer, if
the innings ends first)? One joint answer, not two. It must move sensibly after each ball. And does what *just
happened*, beyond the score, change it?

**Table.** `leap-results/next6.pkl`: one row before every ball of the first two innings. IPL 2016-26, BBL 2018-26, full
20-over matches with no revised target. No super overs. A row knows only what the live page would know at that moment:

- **A, scoreboard:** league, innings, legal balls bowled, balls into the over, score, wickets, scoring level (par),
  runs needed and rate needed in a chase, legal balls left, runs and wickets in the last six and last 12 legal balls.
- **B, crease:** balls faced and runs of striker and partner, legal balls since the last wicket, whether a new
  batter is still to be known, whether the striker is known (after an over ends we work out who is on strike).
- **C, players:** ratings of striker and partner, runs and wickets, for the phase. The bowler's ratings and special match-ups, only
  if this over has begun. At an over's start the next bowler is not known, so the average over those who have
  bowled and have overs left. All ratings fitted on days before 1 January of that year.
- **D, what just happened:** in the last six and 12 balls: dots, boundaries, mis-hits (read from descriptions), extras.
  The striker's and the partner's last six balls: runs, dots, mis-hits. This bowler's spell today against what
  was expected. Runs so far in this over. The last ball: its runs, whether a mis-hit, whether a wicket.

Outcome: runs (all runs) and wickets (all but retired hurt or not out) in the next six legal balls, extras between
them included, and the same for the rest of this over.

**Answer.** Chances over ten boxes: runs 0-3, 4-6, 7-9, 10-14, 15 or more, each with no wicket or at least one.

**Two kinds of model,** built apart: *Direct* (from the row straight to the boxes) and *Chain* (one ball at a time, the
state moved on after each, by exact sums or simulation). Each year uses only years before. Settings from development only.

**Development, 2020-23.** Log loss over the ten boxes, equal weight to each match, whole matches drawn again.

1. Pick Direct, Chain or their plain average by log loss.
2. Ladder A, A+B, A+B+C, A+B+C+D for the one picked. A step stays only if its 90% upper endpoint is below zero.
3. *Memory check for D:* D's columns taken from another match at a like moment (same league, innings, over,
   wickets; close score and same phase of the over). If real D does not beat borrowed D, it is not about this match.
4. *Updating check:* after 1, 2, 3, 4 and 5 balls of an over, the forecast of the rest of the over against the one made
   before the over began.

**Exam, 2024-26, opened once,** by me and not by a helper. **Pass, for each league apart:** 95% upper endpoint below zero against A; and in
the tenth of moments most worried about a wicket, and the tenth most expecting 10 or more, said and happened are
within 4 points. A league that fails is not shown. These seasons were seen in other studies, so the last word is with live matches.

## Changed on 23 December, before any score was seen by the judge

After an outside review of the plan and the half-built models. Each point was checked first.

- **Mis-hits are out.** The reader that finds them learned from labels up to 2024, so a 2020 forecast would lean on later
  seasons. The scramble test cannot see that. D is now D1 (runs, dots, boundaries, extras, last ball) and D2 (this bowler's
  spell today), and each must earn its place. The full brain is A+B+C+D1+D2.
- **Free hits are in,** in block A. A wicket falls on 0.5% of them and 5.1% of other balls.
- **Two questions, two forecasts,** never compared with each other: the next six legal balls, and the rest of this over. The
  over's final total is what has been scored plus the second. The updating check uses only the rest of the over: the forecast before the
  over, with the balls already bowled taken as known, against the fresh one.
- **Fairer memory check.** The borrowed match must agree on league, innings, balls into the over, wickets, runs and wickets in the last six
  balls, and be within one over. Runs this over stay the row's own. So the borrowed numbers never contradict the scoreboard.
- **Before the exam** these are fixed and committed: both models, settings, average weight, steps kept, the scorer, and how
  many settings were tried. The development gain of the one picked is flattered by that search; the exam is not.
- 2024-26 is a held-back set for this model only. Other studies have used those seasons.

## Development, 2020-23: the average wins, with the crease and the players

487 matches, 116,878 moments. Log loss over the ten boxes, scored by `judge/next2.py`, not by the makers of the models.

| | Next six balls | Rest of this over |
| --- | --- | --- |
| Direct, A+B+C | 1.99842 | 1.50247 |
| Chain, A+B+C | 1.99417 | 1.49624 |
| **Plain average, A+B+C** | **1.99305** | 1.49633 |

With every block in, the average beats Chain for six balls, -.0018 [-.0026, -.0009], and Direct, -.0053 [-.0060, -.0045]. For the rest
of the over the average and Chain are level.

| Step, in the average | Next six balls, 90% | Rest of this over, 90% | |
| --- | --- | --- | --- |
| B, crease | **-.0029 [-.0035, -.0022]** | **-.0025 [-.0030, -.0021]** | kept |
| C, players | **-.0047 [-.0058, -.0036]** | **-.0057 [-.0067, -.0047]** | kept |
| D1, what just happened | -.0003 [-.0006, +.0000] | -.0002 [-.0004, +.0000] | dropped, narrowly |
| D2, this bowler's spell | +.0003 [+.0001, +.0004] | +.0002 [+.0000, +.0004] | dropped, worse |

**What just happened.** In Direct, real recent balls beat borrowed ones by .0010 [.0007, .0014]. That is not a pass: adding the real ones did not
improve the forecast, so the borrowed ones most likely just misled the model. The score, how settled the batters are and who they are carry most of it.

**Updating.** For the rest of the over, the fresh forecast beats the one from before the over by .033 [.029, .036] in 240 matches drawn at
random, and by .027 [.024, .030] once the old one is also told the score. It knows who is bowling and who is on strike.

**Checks by the judge.** Score columns and outcomes of all 195,167 development rows recomputed with other code: no errors in the outcomes. Chain
refitted gives its saved forecasts. It stops at the target, at ten wickets and at the last ball, and cuts wickets on a free hit from 5% to 0.7%.

**Fixed for the exam:** `six_table.py`, `six_chain.py`, `six_direct.py`, the plain average, blocks A, B and C, in `six_exam.py`. The scoreboard it
must beat is the same average with block A only. Settings tried: 14 for Direct with 6 mixing weights, 7 or so for Chain, on 2020-22 or before.
One repair to Chain (a new bowler's spell) came after seeing 2020-23 scores; it touches only D2, which is dropped.

## Exam, 2024-26: pass in both leagues

Opened once on 23 December 2026, with the code of commit `a22e024`. Change in log loss against the same model with the scoreboard only, 95%.

| | Change | Matches | Wicket, most worried tenth: said, happened | 10 or more, top tenth: said, happened | |
| --- | --- | --- | --- | --- | --- |
| Six balls, IPL | **-.0089 [-.0116, -.0063]** | 210 | 47.2%, 46.9% | 68.0%, 66.6% | **pass** |
| Six balls, BBL | **-.0112 [-.0141, -.0083]** | 104 | 50.1%, 48.7% | 57.0%, 57.8% | **pass** |
| Rest of over, IPL | **-.0099 [-.0122, -.0075]** | 210 | 38.5%, 39.2% | 54.5%, 55.4% | **pass** |
| Rest of over, BBL | **-.0108 [-.0132, -.0084]** | 104 | 40.1%, 39.5% | 43.7%, 44.9% | **pass** |

Every league and season beats the scoreboard alone, for both questions. Single seasons are less exact on risk than the pool: in six balls, 10 or
more in IPL 2024 (said 63.6%, happened 69.2%) and 2026 (69.6%, 65.5%), a wicket in BBL 2026 (50.7%, 44.9%, 29 matches); for the rest of the
over, 10 or more in IPL 2024 (49.7%, 55.8%). A fast change in scoring can put it a few points out.

**What a pass means.** Knowing the crease and the players says more about the next few balls than the score does. The gain is small, since most of six
balls is chance, and the top tenth owes much to the clock (late overs). It says nothing on who wins or what a captain should do. The live
page must give the same numbers as this code before it shows any, and its forecasts are to be saved before the balls.

## The very next ball: rules, written before scoring

The live page wants to say how likely a dot, a one, a four, a six or a wicket is on the next ball. Chain works these out as its first step, but
the exam above did not judge them. Seven outcomes: dot, one, two or three, four or five, six, wicket, wide or no-ball. Chain alone, blocks A+B+C, each season
2024-26 fitted on the years before it. **Shown only if, in each league:** (1) log loss beats the same model with block A only, 95% upper endpoint below
zero, whole matches drawn again; (2) for each outcome, said and happened agree within 1.5 points over all balls, and within 3 points in the
tenth of balls where it is thought most likely. An outcome that fails (2) is not shown. These seasons have been opened, so this is a weaker test than a fresh one.

**Result, the same day: pass.** `judge/six_ball.py`, run once. Log loss against block A: IPL -.0094 [-.0108, -.0079], 210 matches; BBL -.0117 [-.0135, -.0099],
104. All seven outcomes pass in both leagues. The furthest out: a one in the BBL, said 38.9%, happened 37.6%; a six in the IPL's likeliest tenth, 16.2% and 14.3%. In the likeliest tenth for a wicket,
said and happened were 10.4% and 10.1% in the IPL, 11.5% and 10.6% in the BBL.

## Live, from 2026-27: rules, written before any forecast was saved

The page's brain is the exam's recipe refitted on every season. Player ratings are as of the day of the export, not 1 January, so they are fresher than in the exam. The page's
reading of ESPN's ball list was compared with this table on 12 matches of 2026: 2,827 rows, equal in all but two (a man retired hurt, and who faced after a
four-wide) up to rounding.

`companion/sixes.py`, run by the recorder, saves the page's own forecast after every ball it sees, from the page's own code, with the time and hashes of the brain and of the scoreboard-only model.
Each line also carries the hash of the line before it, and the match is left out if that chain is broken. The first forecast for a ball stands; an older list served again adds nothing. Afterwards each is marked
with what the balls brought. **It counts only if saved before ESPN's time for the next ball.** The rest are counted as missed, never filled in. A match shortened or with a revised target is left out, by the
ball limit and by target = first innings + 1.

**One verdict, at the first 100 marked matches with any forecast in time, both leagues together.** Six balls, ten boxes, each match equal weight, whole matches drawn again. Pass: log loss beats **the same
recipe with the scoreboard only** (block A, fitted once on every season to the end of 2026, frozen: `judge/six_end.py board`), 95% upper endpoint below zero; and in the tenth of forecasts most worried about a wicket, and the
tenth most expecting 10 or more, said and happened are within 6 points. The gap to the usual chances is reported beside it and decides nothing. A change to the brain's code or numbers, or to what counts as usual, starts a new count; new player ratings do not.

*These rules were changed on 23 December 2026, before any live forecast had been saved.* The first version compared with the usual chances only, which a scoreboard alone would beat, and stopped at 40 matches, too
few to see a gain half as large as the exam's. The tilt for the first six overs (last section) was added the same
day, also before any was saved. The scoreboard-only model gets its own tilt, found the same way and saved with each forecast, so the contest is still about who is playing and how set they are. Tilts are inputs, like player ratings.

**One repair after the exam.** Chain asks "under six balls faced?" of an average that should be exactly 6 and could come out as 5.999999999999999, so the answer hung on rounding in the
last digit and on the computer. `six_chain.py` now puts such averages right. On 8,000 balls drawn from 2024-26 no chance moved by more than .0044, and Chain's log loss moved by -.0002. The page's
copy (`website/js/six.js`) gives Python's answers within .00001 on 300 hard cases.

**Seen while building the page:** scoring at the start of an innings has jumped. In a draw of IPL chases since 2025, before the first ball the refitted brain said 29% for 10 or more in six balls and it happened
in 42% of 148. It is too low there. Not fixed here: a fix is a new model and needs its own rules.

## A chase that is nearly won: rules, written before scoring

A review found that with 2 needed off 12 the brain gave 5% to ten or more runs. Chain stops at the target. Direct does not, and the plain average lets its impossible runs back in. The exam's overall
score hid this. Four candidates: **(A)** the average as examined; **(B)** Chain alone; **(C)** the average, with Direct's boxes set to nought wherever Chain gives less than one in a
million, then scaled back to one; **(D)** C, and Chain alone when 6 or fewer are needed. Only this list, no tuning.

Development, 2020-23, each season fitted on those before. Scored only on balls where the four can differ: chases needing 22 or fewer, and the last three legal balls of an innings. Log loss over the ten boxes, equal
weight to each match, 90% ranges. C replaces A if its upper endpoint against A is below zero. B or D replaces C only if it beats C in the same way. The chosen one is then
reported on 2024-26, which has been opened already, so that is a check for harm and not a new exam. The exam result above stands as it was.

**Result, the same day.** 2020-23, 486 matches with such balls, six balls: C against A -.0043 [-.0047, -.0039]; D against C -.0030 [-.0052, -.0007]; B against C -.0011 [-.0087, +.0071]. **D is used for the six balls.**
For the rest of the over, C against A -.0026 [-.0029, -.0023], and D did not beat C (-.0009 [-.0029, +.0012]), so **C is used there**.
Harm check on 2024-26, 314 matches: six balls, D against A -.0038 [-.0062, -.0011]; the over, C against A -.0028 [-.0031, -.0025]. There D was no better than C (+.0012 [-.0014, +.0040]); the choice stands as the rule made it.
With 1 to 3 needed, A said 4.6% for 10 or more in 2020-23 and it never happened; now it says nought. Everywhere else the forecasts are as examined.

## The start of an innings: rules, written before any candidate was scored

**What was seen.** Before the first ball of an IPL chase since 2025 the brain says 29% for 10 or more in six balls; it happened in 42% of 148. From 2016 to 2023 it happened in 17-24% of chases a season. Teams have changed how they
start, and a model that weighs all seasons alike is slow to notice. The hole was found by looking, so part of it may be luck.

**The idea.** Learn from the brain's own recent misses. Before each match, take that league's last 100 earlier matches (by date) and find one number, the tilt, that would have made the brain's chances fit them best. The ten
chances are multiplied by exp(tilt x 0, 1, 2, 3, 4) for the five run boxes, whatever the wickets, and scaled back to one. The tilt is pulled towards nought: a normal prior with spread s, and a match counts as one look for every
six balls in the stretch. The brain that forecasts season Y is fitted on the seasons before Y, and its misses are taken from its own answers, as they would be on the page, including on matches it was fitted on.

**Only the first six overs.** Candidates: **(P)** one tilt for each league; **(Q)** one for each league and innings; **(R)** as Q, and balls 0-11 apart from balls 12-35. Each with s = 0.1 or 0.2. Six candidates, no others.

**Choice, 2020-23.** Every ball of the first six overs, log loss over the ten boxes, equal weight to each match, whole matches drawn again. The candidate with the lowest loss is used only if its 90% upper endpoint against no tilt is below
zero. Otherwise nothing changes, and the hole is only written on the page.

**Then 2024-26, once.** The hole was seen in these seasons, so this is not a fresh exam. The tilt goes on the page only if, in each league, the loss is no worse than without it (mean change at or below zero), and if at balls 0-11 of an IPL
chase, 2025-26, the gap between said and happened for 10 or more gets smaller. The live count is the fresh test.

**Result, the same day.** Development, 487 matches, change in loss against no tilt: P -.00104 and -.00105 (s = 0.1, 0.2), Q -.00099 and -.00098, **R -.00118 [-.00220, -.00018]** and -.00108. **R with s = 0.1 is chosen.**
2024-26, 314 matches: -.00306 [-.00521, -.00092]; IPL -.00399, BBL -.00119 [-.0040, +.0017]. Both at or below zero. At balls 0-11 of an IPL chase in 2025-26 the brain said 43.7% for 10 or more, with the tilt 45.3%, and 47.2%
happened. **Both conditions hold, so it goes on the page.**

**What it did not fix.** The very first ball. There, in IPL chases of 2025-26, the brain said 27.5%, with the tilt 28.9%, and it happened in 41.9% of 148. In BBL chases: 18.4%, 21.4% and 34.6% of 78. That was looked at after the choice, and
no candidate was changed for it. The next-ball chances are not tilted.

## Run-outs: rules, written before scoring

**What was wrong.** When Chain imagines a wicket in the balls ahead, the man facing is always the one out and the new man always faces. Counted on matches to 2023: with no run taken that is true of nearly every wicket, but when a run
was taken the partner was the one out 40% of the time, and after any run-out the man left in often faces. A run off the bat or a partner run out is only about 3% of wickets, so the gain can only be small.

**The change.** No new model and no tuning. Each way a wicket can fall is split by who is out and who faces next, in the shares counted in the seasons before (IPL from 2016, BBL from 2018). Only run-outs are split. For all other wickets the
striker is out and the new man faces, which has been the law since 2022.

**Used if it does no harm,** since it is how cricket works: on 2020-23, all balls, six-ball log loss of the page's average, equal weight to each match, the 90% upper endpoint against the old way is below +.0002. Then the same on 2024-26,
each league apart. If either fails, the old way stays.

**Result, the same day: no harm, and next to no gain.** 2020-23: -.000003 [-.000010, +.000005], 487 matches. 2024-26: IPL -.000024 [-.000038, -.000010], BBL -.000016 [-.000030, -.000001]. The middle ball moves by .0001 and the
largest single move of any chance was .0044. It is used because it is right, not because it helps. `judge/six_runout.py` counts and scores; the sums agree with plain simulation.
