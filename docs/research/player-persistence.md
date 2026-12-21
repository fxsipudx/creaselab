# Which observed T20 player rates repeat?

Descriptive reliability, not a forecast or a claim about intent. Freeze
one primary contrast: IPL lag-one Pearson correlation of a bowler's
boundary rate conceded minus that of credited wicket rate, on identical
player-season pairs. Both rates use legal deliveries. Report a paired
95% percentile interval resampling whole players with all their pairs,
5,000 draws, seed 42. Positive lower endpoint supports greater observed
repeatability, not better causal skill or an optimal decay parameter.

## Design before scoring

- All available regulation attempts in six 20-over, six-ball archives
  through 2026. IPL, CPL, PSL and men's T20Is by match start year
  (PSL pandemic resumptions stay together); BBL and SMAT by first
  year of the competition season label. Exclude partial BBL 2026/27.
  SMAT gaps remain missing. Cross-league identifiers are Cricsheet IDs.
- Within competition and role require 60 legal balls in both seasons,
  exact season-index gaps 1, 2, 3; equal weight per pair. Report counts.
  Boundary = off-bat four or six, not all-run. Wicket = bowler-credited
  dismissal of striker. Also measure 1-3 bat runs per legal nonboundary,
  team dots per legal ball, bowling wides/no-balls per attempt, and
  early (overs 1-6) and late (16-20) share of own legal balls as role
  descriptors, not measures of field restrictions or skill.
- Subtract peer rate within competition, season, innings, phase and
  pre-ball wicket bucket (0-2, 3-5, 6+), excluding the player in that
  role. Back off to season peers for empty cells. Subtract pooled
  long-term venue residual from other players, shrunk by 900 denominator
  observations (venue convention). Negate bowling boundary rate for
  suppression in both years; this does not change correlation. No
  adjustment to usage shares. These retrospective means use complete
  seasons, never feed them into live models.
- Off-season coverage: for IPL returners with 60 legal balls in that
  role in consecutive seasons ending 2018-26, count same-role legal
  balls in the other five archives strictly after the previous IPL's
  final day and completed before the next opener, including zeroes.
  Report median, any, 60+ and 300+. Selection on future participation
  is for description only; missing archives are not evidence of inactivity.
- No player changepoint, half-life fitting, winner or ledger changes.
