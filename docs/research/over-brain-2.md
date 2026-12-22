# Can the brain learn match-ups, today's form and wickets?

Written before scoring. Starts from W in [over-brain](over-brain.md): state,
the batters' rating, the bowler's rating.

**Candidates**, each added to W on its own:

- M, match-ups. The joint rating fit gains: bowling type (six kinds) by batting
  hand by phase, each batter against pace and against spin, each bowler against
  left- and right-handers. All shrunk, so thin records count for little.
- D, today. Runs this bowler has given in this innings above what W's rating
  expected, per ball, shrunk by 24 balls. Zero before his first ball.
- C, control. Share of balls the batter mis-hit against this bowler's bowling in
  earlier seasons, against the average for the phase, shrunk by 150 balls. From
  ball descriptions. IPL and BBL only.
- R, rest. Whether he bowled the over before last, and overs bowled so far.

**Development:** seasons 2020-23, both leagues together. A candidate goes
forward for runs or for wickets if its change against W has a 90% upper endpoint
below zero.

**Final exam:** seasons 2024-26, opened once, with all forwarded candidates in
one model per target. **Pass:** 95% upper endpoint below zero against W. Honesty
(slope of actual on said difference between bowlers) must stay in 0.6 to 1.4.
Each league is reported alone. Wickets are shown for a league only if it passes
there.

2024-26 was seen in the first study, for W only, not for these candidates.

## Development, 2020-23

Several builds were tried here, which is what these seasons are for. M hurt runs
(+.054), because it replaced each bowler's own rating with one split across his
type. X was added: his rating stays, and only what is special about the pairing
is added, with one weight for the innings.

| Against W | Runs, 90% interval | Wickets, 90% interval |
| --- | --- | --- |
| M | +.0538 [+.0397, +.0685] | **-.0008 [-.0013, -.0003]** |
| X | -.0244 [-.0483, -.0004] | +.0001 [-.0000, +.0002] |
| **X and D** | **-.0300 [-.0552, -.0047]** | +.0001 [-.0001, +.0002] |
| D | -.0033 [-.0155, +.0088] | +.0000 [-.0002, +.0003] |
| C | +.0078 [-.0005, +.0162] | -.0000 [-.0003, +.0003] |
| R | +.0081 [+.0010, +.0155] | -.0005 [-.0011, +.0000] |

**Sent to the exam:** X and D for runs, M for wickets. Fixed before 2024-26 was
scored.

## Final exam, 2024-26: pass

Opened once. NEW is W plus match-ups and form for runs, match-ups for wickets.

| NEW minus W | Both | IPL | BBL |
| --- | --- | --- | --- |
| Runs, squared error | **-.0685 [-.1096, -.0299]** | -.0491 [-.0995, +.0001] | **-.1078 [-.1706, -.0472]** |
| Wickets, log loss | **-.0015 [-.0023, -.0007]** | **-.0014 [-.0023, -.0006]** | -.0015 [-.0032, +.0002] |
| Honesty | 0.95 | 0.93 | 1.12 |

315 matches. The IPL passes alone on wickets for the first time and misses alone
on runs by a hair. The BBL passes alone on runs; its wicket gain over W is not
clear alone, though W itself passed there. Both are shown for both leagues.

The rating fit rediscovers known cricket. In the middle overs, per 100 balls
against a common level, left-arm orthodox costs 26 to right-handers and 48 to
left-handers, and off spin 39 and 31.

## From one over to a plan

One bowler choice moves the win chance by a median of 0.1 points and by more
than 1.3 points one time in fifty (IPL 2026, 1,863 overs). The page therefore
talks in runs. A wicket is paid for at its worth in runs at that moment, from
the win model.

Judging each over alone was wrong: it blamed captains for saving a good bowler.
The page now solves the whole innings and charges a pick for what it leaves
behind. No random legal plan beat it in 24,000 tries. Match-ups and form count
for the next over only, because later batters are unknown.

On that measure IPL 2026 captains made the best pick 43% of the time and gave up
0.22 runs an over; a random legal bowler gives up 0.30. This replay used ratings
that already contained 2026, so it describes captains and does not test the
brain. A captain who knows about an injury or a plan can be right and look wrong
here.
