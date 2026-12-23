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
