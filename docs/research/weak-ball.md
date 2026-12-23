# Does a batter's weak ball help call the next over?

Written on 23 December 2026, before anything was scored.

**The idea.** A batter is weak against some kind of ball. This bowler bowls it a lot, or bowls it well. So this
over is worse for the batter than their two ratings say, even if they have never met.

**Not the same as before.** [Delivery](delivery.md) added a batter's zone records and a bowler's mix side by side,
ball by ball, and lost. It never multiplied one by the other, and never scored an over.

## What must be beaten

The brain on the page today ([over-brain-2](over-brain-2.md)): X and D for runs, M for wickets. It already knows
pace against spin, bowling type by hand, and the bowler's form today. Same table of overs, `leap-results/brain2.pkl`.

## How it is built

Ball facts: `leap-results/ballfacts.pkl`, wides left out, only calendar years before the over's year, both leagues
together. Types of ball: six lengths, and three lines (off side, stumps, leg side; the wide ones join their side).
Pace and spin (`companion.ratings.styles`, 2 and above is spin) are kept apart. Phase is `ratings.phase`.

- *Usual*: the average of the result over those balls, by league, phase, pace or spin, and type. Results: runs off
  the bat, and any dismissal. *Extra* is a ball's result minus its usual.
- *Batter against a type*, a: extra on that type / (balls + 60), minus extra on all balls of that pace or spin / (balls + 60).
- *Bowler with a type*, b: the same for the bowler's own balls.
- *Share*, s: how much of a type the bowler bowls in this phase, pulled to the usual share p of their pace or spin
  in that phase by 60 balls.

Candidates, averaged over the batters known to be in when the over begins (0 if the bowler's pace or spin is unknown):

- **P, the plan:** sum over types of (s - p) x a. Lengths and lines are each summed and then added.
- **E, the execution:** the bowler's b on this batter's weakest length. Weakest: fewest extra runs (or most extra
  dismissals) among lengths they faced 60 times or more. 0 if there is none.
- **H, have they met:** extra of this batter against this bowler / (balls + 60), after taking off each one's own
  extra on that pace or spin / (balls + 60).

Each has a runs version and a wicket version and one weight for the innings.

## Judging

**Development, 2020-23,** each year fitted on the years before. For each target, only the best candidate goes
forward, and only if the 90% upper endpoint of its change against today's brain is below zero.
**Exam, 2024-26,** opened once, only for what went forward. **Pass:** 95% upper endpoint below zero, both leagues
together. Whole matches are drawn again for the ranges. If nothing goes forward the exam stays closed.

**To understand a failure** (not candidates, development years only):

- O: P with the lengths and lines really bowled in the over in place of s. No forecast can know this. If O does not
  help either, the trouble is that the weakness is not real or not measured, not that the bowler's plan is unknown.
- Do weaknesses repeat? Correlation of a between odd and even matches, for types faced 60 times in each half.

**Known limits.** Lengths and lines are read from text and are right about 54% and 60% of the time on new balls. The
reader was trained on 2018-24 labels, so those years look cleaner than live use would be. Two builds are
made separately from this page and must agree before any number is believed.

## Result, development 2020-23: nothing goes forward

488 matches. Change against today's brain, below zero is better, 90% ranges:

| | Runs, squared error | Wickets, log loss |
| --- | --- | --- |
| P, the plan | +.0025 [-.0034, +.0081] | +.00005 [-.00003, +.00012] |
| E, the execution | +.0083 [+.0007, +.0163] | +.00008 [-.00002, +.00019] |
| H, have they met | +.0020 [-.0005, +.0045] | +.00003 [-.00005, +.00011] |
| O, the balls really bowled (not a candidate) | -.0016 [-.0041, +.0007] | -.00004 [-.00017, +.00008] |

**The exam stays closed.** (This paragraph first said the bowler's plan is not the missing piece. O could not show
that; see the follow-up.)

**Two builds.** A second one, made from this page alone, gave the same P and E for all 24,487 overs. O differs in 25
overs. H was read in two ways (own rates taken off per ball met, as above, or as three separate rates): neither passes.

**A flaw in the rules, found by the second build.** Subtracting two rates that are pulled in by different amounts
makes a good batter look weak against rare balls. Done properly (their own rate taken off each ball first), after
seeing the result above: P +.0032 [-.0035, +.0097] and E +.0079 [+.0016, +.0144] for runs, P +.00007 and E
-.00001 [-.00008, +.00006] for wickets, O -.0056 [-.0123, +.0009] for runs. The answer is the same.

**Do weaknesses repeat?** Odd against even matches, done properly (0 is luck, 1 is perfect):

| | Pace, length | Pace, line | Spin, length | Spin, line |
| --- | --- | --- | --- | --- |
| Runs | .24 | .27 | **.42** | -.07 |
| Getting out | .02 | .09 | .04 | .06 |

One lead: which lengths of spin a batter scores off does repeat. What gets them out does not, in this data.
`weak1.py develop corrected` gives the proper sums.

## Follow-up: how much could a perfect version be worth?

Written on 23 December 2026 after the result above and an outside review of it, before scoring what follows. It is a
study of size, not a new candidate: nothing here can go on the page, and 2024-26 stays closed.

The review was right on three points. "The bowler's plan is not the missing piece" said too much: O mixed the balls
of both batters, had no facts for one over in eight, and used read labels. E compared nothing for 63% of batters
facing spin, who had fewer than two lengths with 60 balls. And the corrected sum was not in the kept script.

So take each ball as it was bowled, to the batter who faced it, 2020-23, with records from earlier years only.

- **Known ball.** Result of a ball = its usual + the batter's own rate + the bowler's own rate, each with one
  fitted weight (years before). Add the corrected a for the type really bowled. Gain in squared error, whole matches
  drawn again, 90% range. Runs and dismissals, pace and spin, length and line; read labels, then human labels.
- **Wrong batter.** The same with a from the batter next to them in overall rate on that pace or spin. A real
  weakness must beat this.
- **True size.** The covariance between odd and even matches of a, not pulled in, over types faced 30 times in each half,
  is the variance of the lasting weakness itself, free of luck. Batters are drawn again for its range. From it: runs an
  over saved by moving two balls of six from a batter's average type to one that is one standard deviation worse for them.

If the true size is under a tenth of a run an over, better length data will not rescue the idea for one over.

### Result: weak lengths are real for scoring, and nothing shows for getting out

Batters with 200 earlier balls, 2020-23. Change in squared error a ball from adding their record on the length really
bowled; below zero is better.

| Runs, by length | Own record | Wrong batter's record | Two balls of six moved to a weak length |
| --- | --- | --- | --- |
| Spin, read labels | **-.0073 [-.0104, -.0041]** | -.0011 [-.0021, -.0000] | .23 runs an over [.18, .27] |
| Pace, read labels | **-.0032 [-.0051, -.0013]** | -.0000 [-.0004, +.0004] | .16 [.12, .20] |
| Spin, human labels | -.0006 [-.0012, +.0001] | +.0012 [+.0000, +.0024] | .21 [.15, .27] |
| Pace, human labels | **-.0047 [-.0080, -.0014]** | +.0034 [+.0002, +.0064] | .24 [.17, .30] |

- **Is it only batting hand against bowling kind?** No. With those taken off first (`weak2.py style`) the read-label gains
  are -.0061 [-.0088, -.0033] for spin and -.0030 [-.0049, -.0012] for pace. Human pace is then not clear:
  -.0032 [-.0068, +.0003].
- **In plain runs, against spin:** on the fifth of balls that were each batter's worst lengths, they scored .13 a ball
  less than their usual level; on the best fifth, .07 more. About 3,700 balls each, one standard error .025.
- **Line does not help** (runs against pace got worse), and **nothing helps dismissals**, by length or line.

**Why the forecast failed though this is real.** A forecast has to guess the balls, and bowlers' usual mixes differ too
little: P moves by .04 runs an over between typical cases. A captain does not guess, they choose. So this is
advice on where to bowl, not a better next-over forecast. "A weak length to stop runs" is backed so far. "A ball to get them
out" is not.

**Not settled.** These are many looks at development years. Read labels come from commentary, which may describe the same ball
differently for different batters; human labels agree for pace but for spin only in the size, not in the known-ball
test. Nobody chose lengths at random. It needs its own rules and a new-season test before it goes on the page.
