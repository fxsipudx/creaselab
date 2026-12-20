# CreaseLab research notes

[Project overview and setup](README.md) | [Reproduction guide](REPRODUCE.md)

These are retrospective experiments, not a preregistered study. Output
paths below refer to local runs. Earlier experiments predate version
control; their manifests identify snapshots, not a complete code history.
The initial Git revision preserves the current implementation only.

**Interpretation after repeated evaluation.** The 2018-25 results are
development evidence across many correlated comparisons. Reported
intervals describe one comparison at a time; they do not adjust for
searching across models or reusing seasons. The scored 2026 season is
exploratory too. Neither period can independently confirm a new claim.
Synthetic recovery checks are not prospective power analyses. Further
winner-model selection on this archive is paused. A confirmatory study
needs a named primary model, comparator, forecast cutoff, metric and
stopping rule fixed before collecting timestamped predictions.

Research question: do phase-specific, opponent-adjusted player ratings beat
team-level forecasts before the first ball? **Not reliably in this sample.**

## Does player information beat the in-play scoreboard?

**No IPL improvement.** The [protocol](INPLAY.md) and A were published
at `3348d73`. This anchors A, not when work on B began. Development only;
the precise player columns were not independently preregistered.
2018-26 natural log loss, averaged within match then across matches:

| Competition | Matches | A | B | B minus A, paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| IPL | 601 | .543724 | .547831 | +.004107 [-.001760, +.010001] |
| BBL | 457 | .522132 | .530398 | +.008266 [-.005558, +.022493] |
| PSL | 308 | .529321 | .592108 | +.062787 [+.023015, +.107746] |
| CPL | 296 | .547762 | .555742 | +.007980 [-.011855, +.028452] |
| SMAT | 741 | .464172 | .432906 | -.031267 [-.052796, -.008280] |

IPL: 4,157 scored checkpoints and 14 void. Only chase over 15 had
a lower B point estimate (-.000542); no checkpoint is a separate test.
SMAT cleared the numeric margin but is a separate development pilot.
PSL's large loss was concentrated in 2018 (33 matches, year delta +.418).
IPL B was worse in five of nine years; this does not establish harm.
The six rating coefficients are shared across checkpoints, so the test
does not address fading player effects or isolate which block helped SMAT.
Keep A. This does not reject every player representation.

B appends six first-batting minus chasing team contrasts (adjusted,
decayed batting and bowling skill by phase) and four signed batting
values. Player histories update only from games completed before match
day. Use the last reconstructed starting XI, not today's final scorecard;
missing lineups and unknown player skills contribute zero. This proxy
can be stale. Order the two batters by descending balls faced then runs;
record those two values for each, negated in the chase. Count no-balls
but not wides as faced; zero the departing player on the checkpoint
delivery. Use four zeros at break. No next-delivery lookup. The fitted
regression and resource table use prior years only. B has no live ledger
integration and this replay is not a prospective test.

## Do pre-start airport observations improve chase predictions?

**No reliable incremental gain.** For 2016-26, 609 of 726 IPL games
matched a unique ESPN fixture by ID, date and teams and had both actual
and control reports. Seven schedules were missing or conflicting, one
date/fixture failed validation, 92 lacked usable observations and 17
lacked controls. Coverage is geographically selective (including no
Pune coverage). Each evaluation year 2023-26 refits on earlier matched
years. The primary test covers 28,347 attempts in 245 eligible chases.

| Chase delivery model | Five-class log loss |
| --- | ---: |
| Progression logistic | 1.285934 |
| Add bowling style and spin x chase | 1.284747 |
| Add start relative to approximate sunset | 1.284602 |
| Add air temperature and dew point spread | 1.284682 |
| Add wind and interactions | 1.284803 |
| Replace weather with same station seven days earlier | 1.284785 |
| Equal logistic/CatBoost blend, style and time | 1.282679 |
| Same blend plus weather | 1.283191 |
| Same blend with earlier weather | 1.283667 |

Weather minus time +0.000201 (paired year interval -0.000455 to
+0.000652). The blend beat its weather control but not omitting weather.
Neither passed both comparisons. Even for 9,877 spin chase attempts,
weather logistic 1.208125 did not beat the control 1.207691. Weather
also worsened logistic losses before and after ten overs separately.
The [2025 wet-ball rule](https://www.iplt20.com/news/article/updates-and-changes-following-ipl-captains-meeting)
allows a request after ten overs of evening chases; the split does not
identify actual changes or estimate a policy effect.

Routine [IEM airport METARs](https://mesonet.agron.iastate.edu/request/download.phtml)
are 30-120 minutes before the ESPN listed start (UTC), not guaranteed
publication times. Use the latest valid observation in that window.
Temperature minus dew point, wind speed, approximate sunset and their
interactions with innings and spin proxy conditions; none measures wet
grass, ball grip, strip selection or actual bowling variation. Bowling
style comes from static metadata. Do not interpret as a causal dew test.
No strip labels were imputed: an [Ahmedabad toss report](https://www.newsx.com/sports/gt-vs-pbks-toss-update-pitch-report-and-predictions-of-ipl-match-17/)
describes a mixed strip, whereas a [preview](https://www.livemint.com/sports/cricket-news/gt-vs-dc-ipl-2025-narendra-modi-stadium-ahmedabad-pitch-report-weather-report-and-more-11745030599477.html)
lists several possible surfaces without identifying the day's choice.

**Model follow-up.** With no weather, timing or added style features,
average 50/50 the annually refitted logistic and CatBoost probabilities
from the progression design. In 36,371 first-innings attempts the blend
scored 1.279571 vs 1.280650 and 1.281661. In 32,706 chase attempts it
scored 1.284284 vs 1.286095 and 1.286054. The blend beat both in each
innings in all four years. These are overlapping retrospective checks
on the same IPL archive, not independent replication or winner evidence.

## Does nonlinear prediction beat a refreshed baseline?

**CatBoost passed the fixed-training screen, but not the annual-refit
check.** Both models received the same sparse one-hot progression `full`
matrix, without native target encoding. Select each on 2021-22 after
training on 2016-20, refit through 2022, score 2023-26. All five chose
logistic C=.01 and 300 depth-six trees. Lower five-class log loss wins.

| Competition | Attempts | Logistic | CatBoost |
| --- | ---: | ---: | ---: |
| IPL | 69,077 | 1.289000 | 1.287578 |
| BBL | 38,189 | 1.237013 | 1.237777 |
| CPL | 30,929 | 1.282950 | 1.282733 |
| PSL | 33,446 | 1.280205 | 1.279951 |
| SMAT | 41,270 | 1.268490 | 1.265920 |

IPL trees minus logistic: -0.001422 (paired calendar-year interval
[-0.002490,-0.000363]), negative after dropping each year. Three of
four external point estimates improved, though CPL and PSL intervals
crossed zero. A wider validation grid selected 600 trees for IPL
(1.287419); other choices were unchanged. With a strong artificial
interaction between balls faced and chase pressure the losses were
1.337209 logistic vs 1.320105 trees. This is conditional sensitivity,
not simulation. IPL multiclass Brier scores were .673125 vs .672790.
Boundary binary log loss improved (.490909 to .490156), but striker
dismissal worsened (.193355 to .193598).

IPL boundary frequency was 20.02% vs 16.77% logistic and 17.54% trees.
Refitting both before each evaluation year using all previous years and
the original settings lifted predictions to 17.86% and 18.09%. Logistic
now scored 1.283228 vs 1.283741 for trees (difference +0.000513,
[-0.000110,+0.001122]). Both improved more from refreshing than the
original gap. This follow-up does not establish a superior architecture.
More training data, changing scoring rates and player turnover are not
separated. Venue is not a pitch measurement. No dew or pitch labels were
available in the IPL archive, and no causal weather claim is supported.

Exploratory direct IPL remaining-run RMSE (ridge vs trees): 3 overs
36.04 vs 35.94, 6 overs 29.77 vs 29.28, 10 overs 22.83 vs 23.15,
15 overs 14.29 vs 14.12. Same conditional sample as the environment
study, starting XIs, venue, sides, year, score, boundaries and wickets.
These are separate endpoint fits, not a simulation of the delivery model.
No winner model change.

## Do first-innings surprises predict the chase?

**No reliable improvement over the scoreboard.** At the innings break,
predict runs through the 36th legal delivery of the chase. The IPL model
had to beat both the score/wicket model and a similar earlier game's
surprises overall and after omitting each evaluation year's scores.
The primary comparison failed. RMSE (runs) on 2023-26 matches:

| Competition | Games | Scoreboard B | Updated E | Earlier game |
| --- | ---: | ---: | ---: | ---: |
| IPL | 281 | 15.136 | 15.119 | 15.250 |
| BBL | 154 | 12.202 | 12.260 | 12.324 |
| CPL | 125 | 14.305 | 14.505 | 14.556 |
| PSL | 138 | 12.632 | 12.729 | 12.538 |
| SMAT | 138 | 14.418 | 14.648 | 15.243 |

IPL E minus B: -0.017 runs, descriptive year-bootstrap interval
[-0.182,+0.144]. Omitting 2025 or 2026 gave +0.015 or +0.057.
E minus earlier-game control: -0.131 [-0.323,+0.076]. SMAT has only
eight qualifying games in 2024 and 130 in 2026. First-innings remaining
run RMSE also worsened in IPL: B vs E at 3 overs 30.508 vs 30.679,
6 overs 26.112 vs 26.243, 10 overs 20.863 vs 20.985 and 15 overs
13.741 vs 13.798. Only future runs are scored at these cutoffs.

Secondary IPL chase boundary-count RMSE improved from 3.158 to 3.121
but worsened elsewhere. Wicket RMSE rose from 1.224 to 1.241. In a
post-hoc check, replacing surprises with raw scoring, boundary and wicket
rates gave 3.123 for boundaries and 15.094 for runs. There is no clear
need for the more complex adjustment. A synthetic shared shock added
to first-innings rates, total and chase targets gave run RMSE 15.365
(B), 15.334 (E), 15.191 (control). Even this artificial run signal
was not reliably isolated beyond the scoreboard. The shock is a feature
perturbation, not a cricket simulator. Do not infer that conditions
never persist or promote this model into winner forecasts.

Fit each competition separately. Starting in 2019, train delivery ridge
regressions on 2016 through the prior year, using the progression
baseline plus striker progression. Compute observed minus expected team
runs, bat boundaries and team wickets per attempt. A uses year, venue,
teams and reconstructed starting XI identities. B adds score and wickets
and their squares (score determines the target). C adds run deviation;
D adds all three deviations. E shrinks each deviation by n/(n+60) and
after six overs also includes the first 36 attempts, not 36 legal balls.
This fixed shrinkage is not a fitted match-specific Bayesian model;
standardization largely cancels constant scaling. The placebo uses the
same design with rates sampled from one of ten closest earlier completed
matches by absolute run gap plus six times absolute wicket gap. Fit the
endpoint ridge models on earlier years only, refitting each calendar year.

Retrospective sample: unadjusted 20-over targets, complete first innings,
two disjoint starting XIs and a chase reaching 36 legal deliveries.
This last condition is known only afterwards and restricts every cutoff;
results are conditional, not all-match live performance. Six overs need
not equal the competition's fielding restriction period. A target already
contains information about conditions and changes chase tactics; this
tests incremental forecast value, not a causal pitch effect.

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

## Do predicted delivery characteristics help forecast scoring?

**No improvement from the live bowler update.** We tested six-category
delivery log loss on 67,291 attempts in 279 IPL matches, 2021-24. The
screen required E to beat B and D overall and when excluding each season's
scores in turn. Lower is better. Wicket and 4/6 columns are binary log
losses derived from the same probabilities. The latter tracks the existing
four or six-plus total-run classes, not necessarily a bat boundary;
wickets take priority over illegal deliveries and run classes.

| In-play model | Six categories | Wicket | 4/6 |
| --- | ---: | ---: | ---: |
| A: player and matchup histories, score and state | 1.381340 | .198168 | .462674 |
| B: A + last three outcomes and last-bowler flag | 1.377632 | .198394 | .460623 |
| C: B + unordered recent delivery tags | 1.378400 | .198872 | .460760 |
| D: B + predicted length, line and variation probabilities | 1.378587 | .198882 | .460576 |
| E: D + bowler-specific in-innings update | 1.379448 | .199056 | .460661 |
| E with update category names permuted per match | 1.380818 | .199082 | .461249 |

Type models fit earlier seasons starting in 2019, including for the
second-stage training rows. Their predictions use context and the last
three tags and outcomes, unordered. For each field, E adds
`(12 * predicted probability + prior category count) / (12 + prior tagged attempts)`
for this bowler in this innings. This is a heuristic, not an independent
Bayesian prior: some recent balls contribute to both terms. The outcome
model fits earlier seasons starting in 2020, using the delivery study's
regularization. All forecasts precede the current delivery. Availability
of prior tags in real time is not established.

E minus B was +0.001816 (paired season interval +0.000593 to +0.002871).
E minus D was +0.000860 (+0.000393 to +0.001272), worse every season.
These are descriptive percentiles over 256 ordered season resamples.
E beat the shuffled update, but not omitting the update. A synthetic
check imposed a strong relationship between the full-length probability
update and outcomes. E recovered it (1.384131 vs D 1.429071 and shuffled
1.432493). This is conditional classifier sensitivity, not a simulated match.

**Retrospective diagnostic only.** Both models were separately trained
and scored on legal, fully tagged attempts (63,944 evaluation balls).
Adding the actual current tags to B reduced loss from 1.258965 to 1.233063,
4/6 loss from .470851 to .456745 and wicket loss from .202991 to .201886.
Tags may reflect how outcomes were described. The diagnostic is neither
a forecast nor a causal effect. Do not compare its scores to the full sample.

**Exploratory follow-up.** With no tracking labels, adding first-ball
status and log prior non-wide attempts faced by the striker to A improved
each season (pooled 1.375773). Adding inferred free-hit status as well
gave 1.375266. Adding B's recent outcomes and bowler flag on top gave
1.374996, improving only 2023 and 2024. The incremental gain fell from
.003708 to .000270. This is not proof of a causal settling-in effect:
survival, role and game state can all influence balls faced. No change
to the simulator or match-winner model.

## Can we predict what a bowler will deliver next?

**Recent mix helped; exact order did not pass the primary test.** These
are retrospective in-play label forecasts, not predictions of intent,
scoring outcomes or winners. Fit separate multinomial regressions on 2019
through the prior season, scoring each available target in 279 matches
in 2021-24. All variants use the same deliveries within a target. Lower
mean natural log loss is better; different targets have different classes.

| Inputs | Length (67,134) | Line (67,118) | Variation (66,869) |
| --- | ---: | ---: | ---: |
| Pooled training frequencies | 1.49413 | 1.08174 | 1.68609 |
| A: bowler ID | 1.43561 | 1.06911 | 1.08043 |
| B: A + batter, bowler-phase and match state | 1.40079 | 1.05687 | 0.99435 |
| B + previous three outcomes only | 1.40029 | 1.05571 | 0.99331 |
| C: B + last ball | 1.38889 | 1.04279 | 0.90836 |
| D: B + ordered last three | 1.37977 | 1.03601 | 0.88916 |
| B + unordered last three | 1.37948 | 1.03631 | 0.89586 |
| E: D + previous completed over counts | 1.38062 | 1.03551 | 0.88295 |

The primary screen required D to beat B and the unordered model on
length, including after excluding each season's scores in turn. D minus
B was -0.02102; D minus unordered was +0.00029 (descriptive paired
season resampling interval -0.00006 to +0.00091; all 256 ordered draws).
Shuffling the lags within each window gave 1.38171. In a synthetic check
that copied the last known length with probability .75 when available,
ordered loss was 0.86876 vs 1.27466 unordered and 1.27740 shuffled.
This establishes sensitivity to a strong recency effect only.

Variation was a secondary result. D beat unordered by 0.00670 overall,
but lost by 0.00668 on the 34,668 balls following three balls from the
current bowler. In this follow-up subset D lost on all three targets
in all four seasons. At an over transition, order can help distinguish
whose deliveries are most relevant. The pooled gain is not evidence of a
bowler executing a predictable tactical sequence. These linear models
estimate separate lag effects, not arbitrary combinations of deliveries.

Only earlier deliveries enter lag features, with missing fields marked
unknown and all attempts counted, including illegal balls. Histories reset
at innings boundaries. Historical tags may capture annotation conventions;
their availability before the next ball is unverified. The next useful
test is whether the unordered history improves actual run/wicket forecasts
over the same context plus recent outcomes. No winner model was changed.

## Does batting control predict later deliveries?

**Decision: do not add these profiles to the simulator or winner model.**
The primary test added a batter's historical control by delivery zone
to a model already containing scoring and shot selection. To advance,
both label sources had to lower log loss, including after dropping any
one evaluation season from the score. Both raised it in every main season.

We forecast the existing six event categories (dot, 1-3 or 5 runs, four,
six or more, wicket, illegal delivery; wickets take precedence). The batter,
bowler, innings, phase and wickets already lost are known. This is not a
match forecast. All model variants score the same balls, including those
without annotations. Player histories use only matches completed before
the forecast date. Static player metadata is shared by all variants and
is not independently timestamped. The regressions train on 2019 through
the previous season, using the existing delivery model settings.

| Inputs (cumulative unless noted) | 2021-24 log loss | 2025-26 stale labels |
| --- | ---: | ---: |
| A: context, abilities, style and pair history | 1.386020 | 1.435553 |
| B: zone exposure, runs, bowler mix and label counts | 1.386706 | 1.435656 |
| C: batter shot mix | 1.386709 | 1.435884 |
| D: workbook control by zone | 1.387081 | 1.435745 |
| Alternate: C plus mixed-source binary control | 1.387244 | 1.435988 |
| E: D plus footwork and bowler variation | 1.387767 | 1.435660 |

The main evaluation covers 67,291 balls in 279 matches. D minus C was
+0.000373 (season resampling interval +0.000177 to +0.000586); alternate
minus C was +0.000535 (+0.000187 to +0.000974). These are descriptive
percentiles over 256 ordered draws from just four seasons. On 58,592
balls with at least 50 decayed prior paired labels, D minus C was
+0.000393. An exploratory 34,798 further balls in 148 matches tested
aging histories, not contemporary coverage. Annotations stop in 2024.

Only legal deliveries with line, length and shot recorded enter the new
profiles (105,275). Both binary rates use the same 90,080 paired records.
The six zones distinguish leg side, short, and four combinations of
fuller vs other lengths and on-stumps vs other lines. Profiles halve in
weight every 540 days and shrink toward prior values with 60 observations.
No current delivery label enters the forecast. This tests additive profile
features, not every possible interaction or the value of tracking data.

Two follow-up diagnostics, not selection criteria:

- Conditional on the **observed** zone and phase, prior batter residuals
  improved binary control loss from 0.569787 to 0.568167 for the workbook
  but worsened it from 0.620934 to 0.621323 for the mixed source (63,490
  paired deliveries). This checks repeatability, not a deployable forecast.
- Shuffling the control vectors within each match gave 1.387355 on real
  events. In one synthetic positive control with a strong dependence on
  those vectors, C scored 1.390222, D 1.381429 and shuffled 1.390572.
  This checks the classifier given a signal, not power for subtle effects,
  latent skill recovery or the accuracy of either annotation source.

## Results

Natural log loss, lower is better. The primary comparison is adjusted vs team
after the toss. No model was tuned on 2026 scores.

| Post-toss model | 2018-25 (528) | 2026 (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Elo | .71434 | .69346 |
| Team, venue exposure and toss | .69415 | .68265 |
| Player ratings without contextual adjustment | .69533 | .68071 |
| Adjusted player ratings | .69525 | .68068 |
| Adjusted without exposure decay | .69336 | .68740 |
| Adjusted with probability shrinkage | .69526 | .68208 |
| Gradient boosted trees | .69527 | .68715 |

The adjusted model picked 270/528 and 42/73 winners respectively. In earlier
seasons its log loss minus 50/50 was +.00210 (paired season bootstrap 95%
interval -.00780 to +.01096). Only eight seasons underpin this interval.
The holdout improvement over the raw variant was only .00003. Do not infer
that the adjustment works from one season. Pre-toss trees achieved .69192
and .68402; their development interval vs 50/50 also crossed zero.

Generate `backtest/` and `holdout/` for predictions, hashes and metrics.
Each prediction is for the first listed team. The 2026 season has now been
scored: subsequent comparisons on it are exploratory, not fresh validation.

## Run from this directory

Use Python 3.11 and follow the setup instructions in the README first.

```sh
python -m unittest -v
python data.py players ipl_json.zip > players.csv
python forecast.py predict --fixture example.json
python forecast.py validate --out replay-development
python forecast.py holdout --out replay-holdout
python data.py download updated.zip
python forecast.py predict --archive updated.zip --fixture example.json
```

Use a new output directory for each run. The example replays a past fixture.
For a new prediction supply the date, exact venue and canonical team names.
Omit `xi`, `toss` and `decision` for pre-toss. For post-toss supply eleven
distinct starting IDs per side, toss winner and `bat` or `field`. Use only
announced starters. Check `unrated` for unknown IDs; they receive zero
prior strength. Predictions are conditional on a decided match.

## Source and timing

[Cricsheet](https://cricsheet.org/downloads/ipl_json.zip), JSON 1.3.0, 1,243
matches from 2008 through May 31, 2026. The original snapshot hash is in
the reproduction guide. The live URL changes; preserve the ZIP for exact replay.
Credit Cricsheet and check its current attribution and redistribution terms
before publishing. Coverage refers only to matches in the archive.

The archive is retrospective, not a timestamped feed. Starting XIs are proxies:
remove incoming match replacements (including Super Over substitutions),
discard scorecard order and require exactly eleven IDs. No substitute identity
or participation flag is passed to the model. Compare with archived toss
sheets before claiming live equivalence. Pre-toss uses the last starting XI.
Super Over winners count, but those deliveries do not update skills. Official
rain-adjusted winners count. Nine undecided records are unscored; their
observed play can update future ratings. Updates wait until after the last
match date, including for doubleheaders and overnight games.

## Method and limits

Fit coefficients and scaling on earlier seasons only. Update ratings daily.
For each delivery use total runs less five per bowler-credited wicket. Estimate
expected value from phase, venue, season, innings and wickets; adjust for
opponent skill and shrink separate batting and bowling residuals with 100
prior deliveries. Exposure halves annually. These are heuristic assumptions,
not posterior uncertainty estimates. The cumulative variant retains exposure
but uses the same evolving opponent estimates. For calibration, estimate
shrinkage toward 50/50 on earlier out-of-season forecasts from 2013 onward.

The core model does not use externally verified toss times, player styles,
market odds, weather or full Bayesian posterior sampling. The evidence does
not justify treating these probabilities as a proven commercial edge.
Next test: freeze the code, archive hash and primary model before the next
season. Timestamp every input and forecast before play, retain all misses,
then score against official results and identical-cutoff baselines.

## Rule-era simulation experiment

Use `forecast.py` for the original models. The experimental post-toss
simulator is separate because it **did not improve winner predictions**.
The current `simulate.py` also includes the subsequent chase experiment.

```sh
# Only for missing snapshots, reuse existing ZIPs for exact replication:
for key in ipl sma bbl psl cpl t20s_male; do
  test -f "${key}_json.zip" || python data.py download "${key}_json.zip" --league "$key"
done
python simulate.py --fixture example.json --draws 4096
python simulate.py --out new-experiment
```

The six [Cricsheet archives](https://cricsheet.org/downloads/) include IPL
(1,243), Syed Mushtaq Ali Trophy (828), Big Bash (668), PSL (357), CPL
(445) and men's T20 internationals (3,694). Only earlier completed games
can update each forecast. Cricsheet notes 166 withheld international matches
in this snapshot. Player identity uses registry IDs, not names.

### Rule assumptions

- Period 0 pools pre-2023 IPL. The [2023 Impact Player and 2024 two-bouncer
  changes](https://www.espncricinfo.com/story/ipl-2024-to-allow-two-bouncers-per-over-1413422)
  each start a new period. From 2023, substitute a league-average middle-order
  batter and a league-average fifth bowler in the second innings as proxies
  for opposing teams' possible substitutions. No actual changes are inputs.
- [2025 evening ball replacement](https://www.iplt20.com/news/article/updates-and-changes-following-ipl-captains-meeting)
  was optional for the side bowling second after over 10. The 2025+ period is
  a scoring-environment proxy, not an assertion that a replacement occurred.
  No ball-length, dew or ball-change observations are inferred. Review
  [official conditions](https://www.iplt20.com/playing-conditions) each year;
  dates beyond 2026 inherit the last period until updated.
- Rule periods also capture tactics, venue mix and roster changes. The
  experiment cannot attribute a change to any one rule.

### Method

`pooled` uses IPL-wide phase and innings frequencies. `era` shrinks period
frequencies toward that baseline with 1,500 pseudo-deliveries per cell and
adds the Impact proxy. `transfer` also uses non-IPL deliveries at 20% weight,
rescaled for competition scoring frequencies. Empirical Bayes player estimates
use Dirichlet posterior means with 160 IPL phase pseudo-deliveries, 540-day
exposure half-life, separate batting and bowling, and multiplicative relative
rates. These fixed weights are assumptions, not fitted league equivalences.

The simulator tracks strike, wickets, legal balls, four overs per bowler,
no consecutive overs from one bowler and chase completion. It estimates order
and five bowlers from prior workloads. Wickets are simplified to striker
dismissals, wides/no-balls to one extra, and tied simulations to half a win.
The original variants omit rain adjustments, free hits, target-driven aggression, venue effects and
uncertainty over lineups and parameters. At 4,096 draws per variant the
worst-case Monte Carlo standard error is about 0.78 percentage points,
not a measure of real forecast accuracy.

| Winner log loss | Pooled | Era | Transfer | 50/50 |
| --- | ---: | ---: | ---: | ---: |
| 2018-25 | .70997 | .71439 | .71424 | .69315 |
| 2026 (exploratory) | .71745 | .72494 | .73629 | .69315 |

First-innings mean absolute errors in runs, excluding method-adjusted
results and non-20-over schedules, compare the predicted mean to summed
delivery runs. Period labels are start years, not claims about causation.

| Seasons | n | Actual mean | Pooled MAE | Era MAE | Transfer MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018-22 | 310 | 168.2 | 23.20 | 23.22 | 23.00 |
| 2023 | 71 | 183.0 | 28.14 | 25.62 | 25.39 |
| 2024 | 71 | 189.6 | 32.45 | 31.51 | 31.39 |
| 2025-26 | 142 | 193.0 | 31.72 | 29.59 | 29.73 |

## Chase pressure experiment

`simulate.py` also reports `chase`, a variation of `transfer` that reuses
its 4,096 first-innings scores and resimulates only the chase. Probabilities
are for `teams[0]`, not necessarily the chasing team. Reproduce with
`python simulate.py --out chase-replay`; saved results are in `chase-results/`.

Before every simulated second-innings delivery, recompute runs required per
six legal balls (thresholds 6, 8, 10, 12), wickets lost (0-2, 3-5, 6-8, 9)
and time window (starts at overs 0, 3, 6, 11, 15, 18). Multiply player and
era probabilities by the ratio of state to phase frequencies and normalize.
Estimate Dirichlet prior strength per phase from between-cell variation
after subtracting sampling noise, bounded to 30-2,000 pseudo-deliveries.
Empty cells give no adjustment. Fit only on earlier completed IPL chases
with a 20-over target and no revised result method. Actual targets appear
only in training after completion and in retrospective delivery scoring.

| Log loss (lower is better) | 2018-25 | 2026 exploratory |
| --- | ---: | ---: |
| Delivery, phase only | 1.58457 | 1.64796 |
| Delivery, chase state | 1.57547 | 1.63553 |
| Winner, transfer | .71424 | .73629 |
| Winner, chase | .70541 | .68819 |
| Winner, 50/50 | .69315 | .69315 |

Delivery diagnostics cover 60,852 and 8,206 deliveries and isolate the
population distributions, not the full simulator. For 528 development
matches, chase minus transfer winner log loss was -.00883 (paired season
bootstrap 95% interval -.01621 to -.00195). Against 50/50 it was **worse**
by .01226 (interval .00481 to .01832). Only eight seasons inform those
intervals. All 601 prior baseline probabilities reproduced exactly.
Keep this experimental; 2026 has already been inspected. Late chase cells
exclude teams that finished early and may reflect who is still batting
rather than a tactical response to pressure alone.

## Venue experiment: do not promote

Does the ground add information beyond the chase simulator? The tested
adjustment **worsened match-winner log loss in eight of nine seasons**;
only 2022 improved. All 601 original chase probabilities and first-innings
means reproduced exactly. The original forecasting commands are unchanged.

| Period | Matches | Chase loss | Venue loss | First innings MAE, chase / venue |
| --- | ---: | ---: | ---: | ---: |
| 2018-25 | 528 | .70541 | .71206 | 25.07 / 24.80 (520 matches) |
| 2026 exploratory | 73 | .68819 | .69441 | 30.38 / 30.42 (71 matches) |

The paired 2018-25 difference is +.00665 (95% season bootstrap interval
+.00331 to +.00963, eight seasons). Score MAE uses only matches with a
20-over chase target and no result method adjustment. Some shortened
matches still have 20 scheduled overs, so this subset differs from earlier
experiments. Winner loss includes all decided matches.

The adjustment uses IPL deliveries completed before match day. It estimates
ground-specific outcome frequencies by innings and phase, decays exposure
with a 730-day half-life and shrinks toward the contemporaneous IPL rate
with 900 prior deliveries per cell. Multiplying the era probabilities by
this local-to-league ratio retains the player and chase components. Unknown
grounds use the baseline. Four aliases link renamed grounds in Bengaluru,
Delhi, Pune and Mohali; distinct grounds in one city are not pooled.

Historical venue rates reflect the teams playing there as well as conditions.
This comparison does not establish that the pitch is irrelevant. A useful
follow-up would estimate venue effects on residuals after accounting for
team strength, rather than applying the raw ground averages twice through
player histories and venue rates.

Run `python venue_study.py --fixture example.json` or
`python venue_study.py --out venue-replay`. In `venue-results/`, `transfer`
means the unmodified **chase** control for this comparison; `venue` is the
experimental variant. Both probabilities refer to the first listed team.

## Batter-bowler matchup study: no reliable winner improvement

The experiment uses the original chase simulator, not the rejected venue
adjustment. `transfer` is the unchanged chase forecast, `style` adds batting
hand vs bowling category, and `pair` also adds directed head-to-head history.
`coin` is 50/50. Predictions refer to the first listed team.

| Winner log loss | Matches | Chase | Style | Style + pair |
| --- | ---: | ---: | ---: | ---: |
| 2018-25 | 528 | .705406 | .705898 | .705400 |
| 2026 exploratory | 73 | .688194 | .687060 | .688623 |

For 2018-25, style minus chase was +.00049 (paired season bootstrap 95%
interval -.00193 to +.00276). Pair minus style was -.00050 (-.00265 to
+.00148). Neither interval excludes zero. Both variants picked 45 of 73
winners in 2026 versus 43 for chase, but pair had worse probability loss
than chase. This season has been examined repeatedly and is not a new test.
All 601 control probabilities matched `chase-results/` exactly. At 4,096
draws, small differences can reflect Monte Carlo noise.

### Inputs and interpretation

[cricketdata player_meta](https://pkg.robjhyndman.com/cricketdata/reference/player_meta.html)
is a 24 March 2025 snapshot of ESPNCricinfo profiles. Match by Cricsheet ID,
never name. Only batting and bowling styles are used. The local CSV covers
782 of 809 roster IDs. It is not a historical profile feed, so earlier
forecasts assume static attributes and are retrospective. Verify source
terms before redistribution; the CSV is excluded from version control.

Across 144,671 non-Super-Over deliveries in evaluated matches, 140,502 had
both a known hand and an unambiguous bowling category. Right/left pace,
offbreak, legbreak, left orthodox and left wrist spin are separate. Missing
or mixed styles get no style adjustment. Only 16.6% of deliveries had 12+
prior balls from the same bowler to the same batter in that phase. These
are coverage diagnostics, not inputs based on actual future matchups.

For each phase, use only prior completed IPL games. Estimate the expected
outcome distribution from batter and bowler marginal frequencies smoothed
toward the population (160 deliveries each). Shrink joint frequencies
toward this independence estimate (900 deliveries for styles; 160 for
specific pairs, with style already included in the pair expectation).
Multiply simulated rates by the joint-to-expected ratio and renormalize.
These are fixed assumptions. Neutral substitute proxies get no adjustment.
Actual batting order, bowling allocations and selected substitutes are not
provided to the simulator. Matchup selection by captains may still confound
observed rates. A direct delivery-level comparison would distinguish poor
interaction estimates from poor forecasts of who faces whom.

### Reproduction

Use the six ZIPs listed above. If `player_meta.csv` is missing, fetch it
from `https://cran.r-universe.dev/cricketdata/data/player_meta/csv` and
compare SHA256 with `matchup-results/manifest.json`; the live file may change.

```sh
python matchup_study.py --fixture example.json
python matchup_study.py --out matchup-replay
python -m unittest
```

## Dynamic player profiles: stop at the delivery test

Can player tendencies predict how two players interact before their first
IPL meeting? The tested interactions **worsened** predictions. They were
not added to innings simulation or match forecasts.

Run `python delivery_study.py --out delivery-replay` with the IPL ZIP and
player metadata described above. `delivery-results/rows.json` contains
match-level counts and summed natural log losses. The `unseen` rows are
a subset of `all`; never add them together. `metrics.json` has weighted
averages, annual splits and paired intervals. These six-class delivery
losses are not comparable to binary winner losses or nine-class simulations.

| Delivery log loss | n | Ability | + style | + history | + interactions |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2018-25 first meetings | 55,013 | 1.404046 | 1.403739 | 1.403531 | 1.404402 |
| 2018-25 all | 127,655 | 1.374996 | 1.375004 | 1.375015 | 1.375800 |
| 2026 first meetings | 7,989 | 1.465623 | 1.464964 | 1.464768 | 1.466513 |
| 2026 all | 17,523 | 1.447395 | 1.447081 | 1.447323 | 1.448429 |

Primary test: first meetings in 2018-25. Interaction minus history was
+0.000871 (95% paired season bootstrap +0.000556 to +0.001113; 5,000
resamples, eight seasons). It was worse in seven of eight seasons. The
advance criterion required a negative interval against the best control.
2026 is exploratory. Secondary check: official style vs ability improved
first meetings by 0.000308, but not the aggregate. This small subgroup
result is exploratory, not evidence of better winner predictions.

### Design and limits

- First meeting means no earlier completed IPL match with this directed
  batter-bowler pair in any phase. All their deliveries in that match
  qualify. Same-day games cannot train each other. A first meeting can
  involve a debutant, who receives a zero profile. Exact-pair inputs are
  neutral for unseen pairs, but fitting with them on other matches can
  change the remaining coefficients.
- Condition on the actual batter, bowler, innings, phase and pre-ball wicket
  bucket. This is a diagnostic, not a pre-match forecast. Include regulation
  deliveries even in undecided matches. Outcomes: dot, 1/2/3/5 runs, four,
  six or more, dismissal, illegal extra. Dismissals take precedence.
- Profiles are separate for batting and bowling. Accumulate deviations from
  expected outcome frequencies by phase, innings/wickets, venue and season,
  subtracting the opposing player's prior phase residual. Role histories
  have a 540-day half-life, with 100 phase and 150 pooled pseudo-deliveries.
  These describe outcomes, not physical delivery characteristics.
- Fit standardized multinomial logistic models on the preceding six seasons,
  then evaluate the next season. Profiles update after completed matches.
  All models include individual profiles and context. Add log style factors,
  incremental pair factors and finally 36 products of the two pooled
  six-component profiles. This tests one interaction design, not whether
  every possible player representation fails. The same retrospective
  metadata caveat applies as in the matchup study.

## Dynamic franchise strength and external benchmark

**Decision: keep the existing forecasts.** Dynamic franchise strength beat
Elo on the earlier seasons, but lost to a constant 50/50 forecast by .00774
log loss (paired season bootstrap 95% interval +.00497 to +.01034). The
single-season market comparison does not establish a forecasting advantage.

| Pre-toss log loss | 2018-25 (528) | 2026 (73) | 2026 matched (71) |
| --- | ---: | ---: | ---: |
| 50/50 | .69315 | .69315 | .69315 |
| Elo | .71434 | .69346 | .69644 |
| Static Gaussian | .70018 | .70753 | .70606 |
| Dynamic, no auction adjustment | .70154 | .69310 | .69459 |
| Dynamic with auction adjustment | .70089 | .69329 | .69490 |
| Existing team regression | .69515 | .69157 | .69084 |
| Existing boosted trees | .69192 | .68402 | .68473 |
| Kalshi midpoint | unavailable | incomplete | .71038 |

`strength.py` uses a probit state-space model. Each team starts at zero
with standard deviation .24. Teams' latent strength difference plus unit
Gaussian noise decides the outcome. After a result, update both marginal
means and variances by conditioning on the winner; discard the resulting
cross-team covariance. Strength deviations halve every 365 days and the
variance moves back toward the starting variance. Entering the 2011, 2014,
2018, 2022 or 2025 season halves retention again. This is a fixed assumption,
not a measurement of roster turnover. Only prior completed results inform
these models; no lineups, prices, toss, home advantage or victory margins.
Static removes both decay and auction resets. The three existing model
controls come from the saved pre-toss files, aligned by ID, teams, date
and result. All 2026 results are exploratory.

### Market protocol

Source: [Kalshi historical market candles](https://docs.kalshi.com/api-reference/historical/get-historical-market-candlesticks),
series `KXIPLGAME`. Take the hourly YES bid and ask closes ending exactly
08:00 UTC (13:30 IST) on the match date, before scheduled afternoon and
evening games. This is not a closing line or an executable price. Require
both sides with positive bid, ask below 1, no crossed quotes and spread
at most .10. Normalize the first team's midpoint by the sum of the two.
Do not use final prices or settlement in the forecasts. Prices are for
evaluation only. The market may reflect news not in the model.

Exact date and team-pair matching excluded Chennai vs Gujarat on April 26
(duplicate markets) and the May 31 final (missing event). For 71 matched
games on 60 dates, dynamic minus market was -.01548; a 5,000-replicate
paired date bootstrap gave [-.03572, +.00627]. It does not account for
cross-date dependence or season-to-season variation. This is not an
estimate of the predictability ceiling. After scoring, the winner on all
71 settled market pairs agreed with Cricsheet.

### Commands

```sh
python strength_study.py --fixture example.json
python strength_study.py --out new-strength-run
python -m unittest
```

For a fresh replication in a clean copy without `strength-results/` and
`market-results/`, run these commands in order. Existing results are not
overwritten. `market_fetch.py` reuses the local `kalshi_ipl.json` catalog
and `quotes/` snapshots when present. The live archive may change. Check
provider terms before distributing any data.

```sh
python strength_study.py
python market_fetch.py
python market_study.py
python market_uncertainty.py
```

`strength-results/` contains predictions, scores and input hashes.
`market-results/` contains the matched tickers, timestamps, quotes, exclusions,
scores and audit hashes. A fixture prediction is for the first team listed.

## Pre-toss squad valuation

**Use the projected XI as an opening-game research aid, not a replacement
winner model.** The roster improved selection for the first game of a
season. Later on, simply repeating the last XI was slightly more accurate.
These splits are exploratory. Counts below are correct starters out of 11,
averaged over team appearances, not the probability of a perfect XI.

| Sample | Team appearances | Projected | Previous XI |
| --- | ---: | ---: | ---: |
| 2020-25 team openers | 56 | 7.84 | 5.34 |
| 2020-25 later games | 762 | 9.40 | 9.49 |
| 2026 team openers | 10 | 7.90 | 6.10 |
| 2026 later games | 136 | 9.18 | 9.29 |

Excluding two new franchises with no prior XI, the first comparison is
7.83 vs 5.54. Candidate pools contained 10.83 actual starters on average
in 2020-25 and 10.95 in 2026, counting additions observed in prior matches.

| Pre-toss winner log loss | 2020-25 (409) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Team rating and venue experience | .69580 | .69343 |
| Team + previous XI ratings | .69681 | .69190 |
| Team + projected XI ratings | .69656 | .69435 |
| Projected + depth, backup gaps and continuity | .69480 | .70215 |
| Frozen pre-toss trees (longer training history) | .69346 | .68402 |

Each new regression uses the same expanding history starting in 2018 and
is refit before each season. Full squad minus previous XI: -.00202 in
2020-25 (paired season bootstrap interval -.00420 to -.00011, only six
seasons), then +.01025 in 2026. The advantage did not generalize.

### Inputs and timing

Credit: [iplt20players.com](https://iplt20players.com/data) (2026), IPL
auction dataset 2018-2027, [version 1](https://doi.org/10.5281/zenodo.25362035),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The local copies
of `players.csv` and `player_seasons.csv` have an `auction_` prefix.
Delivery and starting-XI histories come from [Cricsheet](https://cricsheet.org/).

The contract snapshot is retrospective, not a dated record of fitness,
withdrawals or availability. Use only preseason contract categories and
player identity, country and role, never price or full-season performance.
Ignore blank and replacement contract categories. Only after a prior game
finishes can its starters supplement that season's pool. Missing Cricsheet
IDs get distinct auction IDs, not name matches. Undocumented players are
conservatively counted as overseas. The archive lacks reliable captaincy
and injury timelines; no such effect is claimed.

Select 11 by maximizing decayed experience and recent starts, requiring
at least one keeper, five bowling options including all-rounders, and at
most four overseas players. Selection is a heuristic, not a probability.
`above_backup` compares each starter to the best same-group bench option
allowed by the overseas limit using 16 times mean batting residual plus
20 times mean bowling residual. No compatible backup gives null. This
is a proxy score, not a causal estimate of runs or wins. Depth uses
batting ranks 6-8 and the top five bowling rates. Continuity measures the
fraction of unique previous-season starters in the candidate pool.

### Run

```sh
python squad_study.py --fixture example.json
python squad_study.py --out squad-replay
```

Use `date`, `teams` and `venue` only; any toss or XI fields are ignored.
Optionally supply `"unavailable": {"Delhi Capitals": ["b17e2f24"]}` for
a manual KL Rahul absence scenario. Use canonical team names and exact
IDs. Only use seasons with loaded contracts and earlier training seasons.
The output XI is not a batting order. `probs.squad` refers to the first
team. Scored forecasts, projected XIs, metrics and hashes are saved in
`squad-results/`. The original winner pipeline is unchanged.

## Direct innings forecasting

**Decision: do not replace the post-toss winner models.** A direct forecast
of first-innings runs avoided delivery simulation but barely improved score
error. The bigger improvement came from waiting until the target was known,
not from adding lineup features to the chase model.

```sh
python innings_study.py --fixture example.json
python innings_study.py --out innings-replay
python -m unittest
```

Supply a post-toss fixture with the two starting XIs. `first` names the
batting side. `normal` and `quantile` are **first listed team** winner
probabilities, before the first ball. `chase_curve` is instead the
**second batting team** win probability at hypothetical targets. For a
target T, use logistic(logit_at_par + slope * (T - 1 - par)). `q10grid`
contains first-innings score quantiles from 5% to 95% at ten-point steps.
`w1_probs` and `w2_probs` are distributions over wickets lost from 0 to
10, based on the 100 nearest historical fixtures. They are diagnostics,
not inputs to the win model. A successful chase ends early, so no
unobserved full-length second-innings total is treated as a label.

### Matched winner forecasts

| Log loss, lower is better | 2018-25 (528) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Frozen post-toss trees (`transfer`) | .69527 | .68715 |
| Frozen adjusted player regression | .69525 | .68068 |
| Chase simulator | .70541 | .68819 |
| Gaussian score integration | .70989 | .68189 |
| Quantile score integration | .70831 | .67989 |

Relative to trees, development loss increased by .01462 for Gaussian
(paired season bootstrap 95% interval +.00158 to +.02951) and .01304 for
quantiles (-.00063 to +.02797). Do not select based on 2026 alone.

Player ratings and venue history update only after completion day. Refit
on prior seasons only. Score models predict deviations from the last 100
eligible first innings. The Gaussian model fits ridge regression for the
mean and squared errors from earlier-season forecasts for the variance.
The other fits ten boosted quantiles and sorts them to prevent crossing.
Integrate logistic chase probabilities over these scores using 41-point
Gaussian quadrature or ten equal-weight quantiles, respectively. Other
inputs include toss, scoring era, venue, Elo difference and phase-specific
batting and bowling strengths. Neither the realized target nor the
shortening indicator enters the pre-match forecast.

### Score and innings-break checks

Only decided matches with 20-over chase targets and no method adjustment
train the models or enter score diagnostics. All decided matches remain in
the primary winner evaluation. On the 520 eligible 2018-25 matches,
first-score MAE was 25.04 runs for Gaussian, 25.20 for the quantile median,
25.07 for rolling par and 25.07 for simulation. Nominal 90% intervals
covered 88.65% and 86.35% for Gaussian and quantile, respectively.

| Innings break only, log loss | 2018-25 (520) | 2026 (71) |
| --- | ---: | ---: |
| Actual first score minus rolling par | .57653 | .57452 |
| Same score plus full context | .58932 | .57329 |

On the earlier seasons, extra features increased loss by .01280 (95%
interval +.00125 to +.02419). The score-only model called 362/520 winners.
This is not pre-match accuracy. `target_check.py` fits the single-feature
control independently and reads saved chase coefficients for comparison.
For fresh replication run `python innings_study.py` followed by
`python target_check.py` in a copy without `innings-results/`. Both retain
existing outputs rather than overwriting them. In `target-check.json`,
`transfer` means the single-feature innings-break control.

## Do player effects travel between teams?

**No promotion.** Adding shared player identities to a franchise model
did not reliably improve pre-ball forecasts. This tests how much can be
learned from win/loss labels, not whether individual players matter.

Unlike [interaction-based T20 ratings](https://arxiv.org/abs/2209.06346),
this model fits the winner directly. Each match contributes one observation
with opposing signs for the two starting XIs. A regularized logistic model
jointly estimates league-specific team, toss and batting-order effects
and one shared coefficient per player. With L2 penalty C=1, feature scales
are .18 for teams, .10 for toss and batting first, .06 for players; these
are assumptions, not estimated variances. Match weight halves every 730
days. Refit on matches completed strictly before the forecast date.
Historical starting XIs are still scorecard proxies.

| Post-toss log loss | 2018-25 (528) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Franchise, toss and batting order only | .69400 | .68837 |
| IPL-only player model (`domestic`) | .69557 | .68778 |
| Six competitions, shared players (`linked`) | .69534 | .69110 |
| Shuffled cross-league IDs | .69589 | .68778 |
| Existing post-toss trees | .69527 | .68715 |

The stated gate required lower paired loss than domestic, shuffled,
trees and coin with season-bootstrap intervals excluding zero. Linked
minus domestic was -.00023 [-.00116, +.00067]; linked minus shuffled
was -.00054 [-.00176, +.00052]. Linked lost to the franchise-only model
by .00135 [+.00015, +.00258]. A single fixed permutation (seed 42)
per fixture shuffles external IDs shared with past IPL or current starters,
including debutants. It preserves external teammate relationships; this
is a placebo, not a permutation significance test.

In 197 development fixtures at least one starter's last decided IPL
appearance was for a different franchise. Linked scored .69677 there,
versus .69668 domestic and .69640 shuffled. On average 21.47/22 starters
had previous external appearances. Twenty external decided matches
failed lineup checks (14 SMA, 6 internationals); none failed in the IPL.

### Synthetic recovery check

Separate diagnostic, not real scores: replace all outcomes on the real
schedule with draws from fixed independent normal player and league-team
effects (logit SD .06 and .18). Across 12 seeds with annual rather than
daily refitting and actual XIs at forecast time, linked beat domestic in
only 6 runs (mean difference -.00004). Knowing the generating probabilities
beat franchise-only by .01339 on average; linked recovered just .00064
against that control. The oracle also knows exact team effects. This small
simulation is not a power estimate, but shows why a negative result cannot
rule out real player effects. One match result provides little information
about which of 22 players contributed.

## Does the cost of a wicket improve player ratings?

**Decision: useful for remaining runs, not promoted for match winners.**
Following the first-innings approach in [Resource Estimation in T20
Cricket](https://www.sfu.ca/~tswartz/papers/perera.pdf), estimate remaining
runs, not a second-innings total censored by a successful chase. This is
a transition model, not a reproduction of that paper or an official DLS table.

Before each season, use earlier completed IPL first innings only. In each
over and wicket state, shrink mean runs and the joint frequencies of legal
deliveries and dismissals toward the same over's pooled rates (150 prior
deliveries). Solve backwards for expected remaining runs V(b,w), with
b legal balls left and w wickets lost. Account for illegal deliveries that
leave the state unchanged. Require nonnegative marginal values for extra
balls and wickets in hand. Zero balls or ten wickets ends the innings.

Delivery value is runs plus the change in V. These values sum to final
runs minus initial V. To isolate the original five-run assumption, only
change the penalty for bowler-credited wickets in player ratings:
V(b',w) - V(b',w+1), where b' is balls left after that delivery. This
is not the causal effect of removing a specific batter. Run outs change
the state but do not give bowlers wicket credit. A second control uses
the same season's table averaged over prior delivery states. Chases,
nonstandard innings and 2008-09 warmup retain five. Prices only update
subsequent ratings after completion, never the current forecast.

1,200 first innings qualified through 2026, including two matches without
a winner. Require a 20-over chase target, no adjusted method and a first
innings ending on 120 legal balls or ten wickets. Three nominally full
records failed the last check (335987, 419155, 501202).

### Remaining runs

Forecast from the first delivery state at each checkpoint. Compare a
training mean, a five-run penalty per wicket and the learned curve. The
latter two are centered to the same prior mean at each checkpoint. Count
only innings reaching the checkpoint. Errors are RMSE in runs.

| 2018-25 | n | Mean | Five | Learned | Learned minus five, 95% interval |
| --- | ---: | ---: | ---: | ---: | --- |
| 6 overs | 521 | 28.46 | 27.22 | 27.04 | -0.45 to +0.09 |
| 10 overs | 521 | 23.96 | 22.28 | 22.12 | -0.31 to -0.02 |
| 15 overs | 520 | 15.82 | 14.67 | 14.28 | -0.52 to -0.26 |

Paired bootstrap over eight seasons, 5,000 draws, seed 42. Checkpoints
are correlated and intervals are not adjusted for multiple comparisons.
The 15-over comparison favored learned values in all eight seasons.
Exploratory 2026 (71 innings): 14.64 vs 14.91 at 15 overs.

### Post-toss winner log loss

| Model | 2018-25 (528) | 2026 exploratory (73) |
| --- | ---: | ---: |
| 50/50 | .69315 | .69315 |
| Existing player regression, five | .69525 | .68068 |
| Learned annual constant | .69540 | .68055 |
| State-dependent penalty | .69452 | .68123 |

Learned minus five: -.00073 (paired season 95% interval -.00162 to
+.00020). Learned minus annual constant: -.00088 [-.00208, +.00044].
Neither comparison establishes a winner improvement. All 601 control
probabilities reproduce the earlier adjusted model within 1e-10.

### Synthetic skill recovery

For each of 20 seeds, simulate 600 innings with known run and wicket
probabilities. Give 100 synthetic batters different boundary and dismissal
rates and the same 400 sampled states. Compare centered average values to
the analytical expected skill differences. Mean RMSE in runs per ball:
fixed .09261, annual constant .07506, dynamic .07631, exact state prices
.08049. Even true marginal costs introduce sampling noise when averaged
over rare dismissals. This checks the valuation component, not the whole
player or winner pipeline. It does not establish a dynamic advantage
over a learned constant. No win-probability-added claim follows.
