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
