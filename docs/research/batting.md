# Batting depth and progression

[Research index](../../RESEARCH.md) | [Reproduction guide](../../REPRODUCE.md)

## Does the quality of waiting batters predict the next delivery?

**Do not promote.** Fit on 2016-22 and score 2023-26 separately in each
competition (211,458 attempts, 917 games). The full interaction model E
needed to beat both role-only depth and shuffled player histories on
five-class log loss. It lost to role-only depth in all five competitions.

| Dataset | Attempts | Progression B | Role | Depth D | Depth + interactions E | Shuffled |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| IPL | 67,871 | 1.292367 | 1.293986 | 1.294910 | 1.295261 | 1.293996 |
| BBL | 38,189 | 1.239728 | 1.241130 | 1.241072 | 1.241526 | 1.241299 |
| CPL | 30,929 | 1.285726 | 1.286427 | 1.286704 | 1.287713 | 1.286824 |
| PSL | 33,446 | 1.284470 | 1.285891 | 1.285892 | 1.286387 | 1.286117 |
| SMAT | 41,023 | 1.278119 | 1.276854 | 1.276373 | 1.277372 | 1.278100 |

IPL E minus role: +0.001275, paired calendar-year bootstrap interval
[+0.000589,+0.001979], worse in each year. E minus shuffled: +0.001265
[+0.000419,+0.002130]. E also worsened boundary loss (.496022 to
.497017), striker dismissal loss (.192516 to .193121) and team runs
per attempt RMSE (1.761079 to 1.761916; separate ridge regression).
Intervals are descriptive over four reused years. In a synthetic check
with outcomes strongly dependent on depth, E recovered signal (1.314598
vs role 1.344598 and shuffled 1.344066). Not a realistic simulation.

Use the progression study's classes, sample rules and context. B adds
striker progression. Add pregame striker ratings, then partner ratings
and live partner runs and balls (C). Role adds count and summed top-seven
propensity of active players not yet seen at either end. Reconstruct XIs
from unordered player sets minus incoming replacements. Apply changes at
the recorded delivery, not earlier. No future batting order or unused
substitute list. Exclude five IPL games and one SMAT game where a batter
appeared before their substitution, plus 14 SMAT games with ambiguous or
overlapping XIs. This is retrospective quality filtering; lineup timing
is not independently timestamped. Previously seen retirees are not waiting.

Update ratings only from games completed before the start date, including
pre-2016 history. Role = (top-seven appearances + 3.5)/(appearances + 6).
For n non-wide balls use (bat runs - 1.25n)/(n+100) and
(.05n - striker dismissals)/(n+100). D adds role-weighted sums of both
and maximum weighted scoring rate; E interacts these with over, required
rate and waiting count. Shuffle rate pairs within five role bands among
historical IDs per date, leaving roles and current batters unchanged.
This is a proxy, not an estimate of actual future batting opportunities.

**Exploratory IPL checks.** E also failed to beat role when refitting
within eras: 1.247112 vs 1.247106 in 2020-22 and 1.302439 vs 1.301080
in 2025-26. For a separate descriptive check, compare above vs at/below
the 2016-22 median weighted waiting scoring rate in each innings/over/
wicket cell (at least 30 training attempts, someone waiting). Weight
overlapping groups by n0*n1/(n0+n1). The gap in observed minus role-model
boundary rates was +1.28 percentage points pooled (66,577 attempts),
but +0.34 matching within year (55,990 attempts); annual gaps +0.29,
+1.75, -0.53, -0.81 points. The share above threshold varied from 63%
to 88%. Overlap and weights also change. Neither intent nor causality
is identified. No innings or winner test was triggered.

## Does a set batter score faster or become safer?

**A higher boundary rate and higher striker dismissal rate can coexist.**
Do not assume that surviving more deliveries makes the next ball safer.
The two questions also use different clocks. [Stevenson and Brewer](https://arxiv.org/abs/1609.04078)
model survival by runs in Tests. [ESPNcricinfo's T20 analysis](https://www.espncricinfo.com/story/do-teams-benefit-when-their-batters-play-long-innings-in-t20s-1324594)
compares risk by score and phase of entry. [Misra's IPL analysis](https://www.cs.columbia.edu/~misra/set-batter-2026.pdf)
uses balls faced and batter-season and over controls. [Ganjoo's primer](https://hganjoo.github.io/t20basics/)
discusses the risk/reward trade-off as resources change. The following
is a separate Cricsheet comparison, not a reproduction of those estimates.

Pair attempts from **different matches** involving the same striker in
the same innings number and over, comparing 0-4 prior non-wide attempts
with 15-29. Equal weight per eligible pair, not per player. Percent of
attempts with a legal bat boundary or striker dismissal respectively:

| 2023-26 | Batters in overlap | Boundary early / later | Out early / later |
| --- | ---: | ---: | ---: |
| IPL | 126 | 14.56 / 21.18 | 3.79 / 4.91 |
| BBL | 111 | 10.78 / 18.17 | 3.75 / 5.16 |
| CPL | 91 | 13.02 / 19.92 | 5.20 / 5.39 |
| PSL | 93 | 13.68 / 20.95 | 3.90 / 4.68 |
| Syed Mushtaq Ali | 160 | 14.97 / 20.29 | 3.71 / 5.32 |
| Men's T20Is | 1,342 | 9.21 / 15.12 | 4.35 / 5.36 |

The 48,802 IPL pairs reuse deliveries and are not independent. The result
also holds directionally weighting overlapping strata by n0*n1/(n0+n1)
and allowing the same match. This controls neither individual innings
form nor changing bowling quality, targets and tactics. Survival and
selection remain; the comparison does not identify intent or causality.

### Future delivery prediction

Fit separately by competition on calendar 2016-22, no refit for 2023-26.
These are retrospective tests, not untouched prospective data. Among
2,985 games the same contextual baseline gained from prior balls faced
in 22/23 available competition-years on five-class log loss, 21/23 on
boundary loss but only 14/23 on dismissal loss. There were no 2025 SMA
games in this snapshot. Calendar years can split a BBL season.

| Dataset | Attempts | Base | + faced | + personal runs | + non-striker balls |
| --- | ---: | ---: | ---: | ---: | ---: |
| IPL | 69,077 | 1.295854 | 1.293082 | 1.293038 | 1.294524 |
| BBL | 38,189 | 1.241987 | 1.239801 | 1.240236 | 1.241249 |
| CPL | 30,929 | 1.287868 | 1.285848 | 1.285742 | 1.287371 |
| PSL | 33,446 | 1.286898 | 1.284574 | 1.284855 | 1.285773 |
| Syed Mushtaq Ali | 41,270 | 1.277509 | 1.276515 | 1.275159 | 1.277386 |
| Men's T20Is | 449,969 | 1.274783 | 1.273022 | 1.272051 | 1.273913 |

The three additions are separate, each a zero indicator and log(1+x).
Personal runs and legal balls spent as non-striker together scored
1.292713 in IPL. Adding faced on top scored 1.292849 (delta +0.000136,
paired year interval -0.000242 to +0.000766). These signals overlap.
Replacing log faced with a shared linear spline (knots 0,1,5,15,30,60)
scored 1.292788. Adding a ridge-shrunk batter-specific slope over the
first 15 balls scored 1.292773, delta -0.000015 [-0.000072,+0.000035].
The slope improved point estimates in all six datasets, but by at most
0.000057 and only the men's international interval excluded zero. These
are descriptive calendar-year bootstrap percentiles, not adjusted for
multiple comparisons, repeated players or overlapping cricket calendars.

Permuting slope identities by year while keeping baseline IDs fixed
scored 1.292822 on IPL. On a synthetic strong player-slope signal the
shared, individual and shuffled losses were 1.314799, 1.309431 and
1.314714. This checks classifier sensitivity, not recovery of latent
skill under realistic survival. Keep a simple progression baseline;
no promotion of individual curves or changes to winner forecasts.

### Definitions and cutoffs

Use the recorded striker, non-striker, bowler, venue, innings and over,
legal ball position, team score, wickets now and on entry, entry phase,
recent scoring, previous wicket, free-hit status, current field restriction
and chase runs per remaining ball capped at four. No future appearance
or actual end-of-innings total is a feature. Recorded powerplays matter:
[the BBL introduced a movable surge](https://www.cricket.com.au/news/3305336).
Only the active interval is used, not a future surge time. Missing intervals
are treated as inactive. The first-innings sample includes shortened
games scheduled for 20 overs; chases require no adjusted method and a
20-over target equal to first-innings delivery runs plus one. This is
retrospective sample selection, not support for live rain revisions.

Outcomes in priority order: striker dismissed (excluding retirements),
wide/no-ball, legal four/six off the bat excluding non-boundaries, other
positive bat runs, zero bat runs. A non-striker run-out changes team
wickets but is not a striker dismissal. No fictitious dismissal is added
for not-outs. The dismissal probability is a discrete per-attempt hazard
while on strike, not survival off strike. The five-class model differs
from earlier six-class studies: their absolute losses are not comparable.
