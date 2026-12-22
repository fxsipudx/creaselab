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
