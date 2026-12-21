# IPL delivery ability: fixed versus component-specific shrinkage

One development replay. Primary question: does C beat B on identical
residual histories? B versus A is a secondary package comparison, not
an isolated vector effect. No winner or opportunity model changes.

- All regulation attempts including illegal deliveries and undecided
  matches. Use `era_ratings` six-class labels, downstream context
  (innings by phase, wicket bucket, balls faced, both phase exposures)
  plus the same pre-day last-100 rolling par from `resource_level` for
  all three. Striker and bowler assumed known before the attempt.
  IPL only, strict completion before start day. Annual 2018-26 tests,
  preceding six years for standardized multinomial fits, C=.01.
- A: original phase-specific adjusted `cricket.Ratings` scalar per role.
  B/C: current phase and pooled residual vectors, 365-day half-life.
  Legal balls: off-bat boundaries excluding all-run, 1-3 off bat, team
  dots, striker dismissal (bowling: credited striker wicket). Bowling
  also includes illegal frequency per attempt. Use credited striker
  wicket as the opponent proxy for batter dismissal and vice versa.
  No batter illegal feature or correction. Both models subtract the
  same opposing phase estimate with 100 pseudo-balls at match start.
- Environment for residuals: phase rate with 100 prior balls (initial
  probabilities .15/.45/.30/.05/.04 respectively), then phase x innings
  x pre-ball wicket bucket with 150 phase pseudo-balls. Decay both with
  730-day half-life. Add undecayed canonical venue x phase residual
  against that baseline shrunk by 900, clip probabilities to [0,1].
  Freeze pre-day estimates for each match. Update only after completion.
- B uses k=100. C recomputes k by role and component each January using
  only earlier IPL player-season residuals (including for historical
  training rows at their own dates). Estimate persistent variance as
  pooled within-player-season distinct-pair residual product minus
  squared grand mean. Divide per-event residual variance less that
  estimate by persistent variance, clip to [50,4000], use 4000 for
  nonpositive signal and 100 with no pairs. Same k for phase and pooled.
  This is a moment approximation, not an identified skill half-life.
- Mean natural log loss per match, then equal matches. C-B primary,
  B-A and C-A descriptive. For advancement require C lower than both,
  C-B 95% paired percentile upper endpoint below zero (10,000 draws
  within year, seed 42) and negative C-B omitting any single season.
  No tuning, live promotion or post-hoc fallback to B.
