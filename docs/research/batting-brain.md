# Who should bat next, and when should they attack?

Written before scoring.

**Moments.** Every wicket (or retirement) that brought in a new batter, IPL and
BBL 2018-26, full matches. Candidates are the announced side, plus any
substitute already in the game, who have not batted. Known: over, score, wickets,
target, the partner, the bowler.

## 1. Who will come in

A choice model over the candidates: usual batting position (last 15 T20 innings
anywhere, before match day) as rank and distance from the vacancy, rating for the
phase, whether he gives a left-right pair, all by phase.

**Pass:** log loss below a rule that only uses usual position, upper 95%
endpoint under zero, and choices given under 7% must happen 3-7% of the time or
less.

## 2. How he will do

Target: runs and dismissals over his first 12 balls (or fewer if the innings
ends), per ball.

- S: phase, over, wickets, innings, required rate, scoring level.
- P: S plus his rating for the phase.
- M: P plus the match-up with the bowling side's remaining overs of pace and
  spin, and with the bowler on.

**Pass, for ranking batters:** P or M beats S on runs and on dismissals, upper
95% endpoint under zero, and one run said is 0.6 to 1.4 runs in fact.

**Order.** If 2 passes, the brain sends in the batter whose order gives the most
expected runs to the end: each man's rating by phase, the balls left, the usual
slow start of a new batter, and the wickets left. This sum is not itself proven;
the page must say so.

## 3. When to attack

No fitting. From the win model already shown: how many runs a wicket is worth
now. From the bowling brain, which passed its exam: which bowler left is the
one to go after.

Development on 2020-23. Seasons 2024-26 are opened once.

## Development, 2020-23

The first start model was too modest: real gaps between batters were 1.7 times
what it said. It gave one weight to every phase and fitted the situation before
the batter. Now each phase has its weight and the two are fitted in turns.

| 90% interval | Runs a ball | Dismissals, x1000 |
| --- | --- | --- |
| P against S | -.0053 [-.0073, -.0033] | -.068 [-.096, -.039] |
| M against P | +.0004 [+.0000, +.0008] | +.000 [-.005, +.006] |

The choice model beat the position rule by .048 log loss and named the next
batter 67% of the time against 64%.

**Sent to the exam:** the choice model and P. Match-ups are dropped. Fixed
before 2024-26 was scored.

## Final exam, 2024-26: pass

Opened once. 3,586 moments.

| | Both | IPL | BBL |
| --- | --- | --- | --- |
| Who comes in, log loss | **-.0319 [-.0432, -.0208]** | **-.0311 [-.0455, -.0174]** | **-.0334 [-.0499, -.0164]** |
| Runs a ball at the start | **-.0053 [-.0085, -.0021]** | **-.0063 [-.0105, -.0019]** | -.0035 [-.0081, +.0012] |
| Dismissals at the start, x1000 | **-.052 [-.093, -.012]** | **-.052 [-.102, -.001]** | -.052 [-.118, +.010] |
| Honesty: runs, dismissals | 1.12, 1.00 | 1.09, 1.02 | 1.07, 0.73 |

The model named the next batter 67% of the time (65% from usual position). When
it gave a man 2-7%, he came in 4.9% of the time against 4.1% said. The BBL is
not clear alone on how a batter starts.

## Batting order rarely matters

Playing out 2,300 real moments from 2025-26, 1,500 times each: the captain's man
was within 0.3 runs of the best choice 76% of the time, and gave up more than
0.9 runs one time in fifty. A new batter scores about 0.4 runs a ball less than
usual on his first two balls in every phase, so a late hitter is not free.

This sum treats each batter's ratings, slow start and dismissal chance as fixed.
It leaves out match-ups, which did not help here, and it cannot see a batter
changing his risk. It is not proven as advice, and the page says so. The friend
disagrees with an order only at a run or more.

## When to attack

What a wicket is worth in runs comes from the win model. It is not a test of
whether swinging works. The page calls risk cheap at 4 runs or fewer and
suggests patience at 11 or more.
