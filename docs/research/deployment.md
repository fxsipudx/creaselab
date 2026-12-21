# Can we forecast actual bowling deployment?

Freeze before scoring. Same IPL first-innings regulation filters and
checkpoint validation as remaining-depth, after overs 6/10/15 (expected
592/591/590), annual 2018-26 tests, only earlier seasons for fitting,
earlier completed days for histories. Predict the starter of every
remaining over from the original cutoff, not a series of refreshed
one-step forecasts. Score only reached overs (including partial and
split overs); report unreached slots. No all-out prediction. Use the
reconstructed active fielding XI as of the cutoff, including unused
bowlers. Keep subsequent entrants outside that pool in a zero-mass OTHER
category and count them; use multiclass Brier, not clipped log scores.
No future substitutions, actual spell progression or scores as inputs.

- A nominal: remaining quota shares, no adjacency constraint.
- B legal: same ticket law conditioned on legal completion.
- R role control: historical phase, exact over and overall workload and
  phase rates in a standardized conditional logit.
- C behavioral: R plus use, spacing, quota and interactions with death,
  historical role and observed match pressure. Learn both on earlier
  reached one-step decisions 7-20 with available starters. Freeze score
  pressure at cutoff; update only the simulated spell state. R and C
  sample legal continuations, excluding dead ends. Full rotations assume
  no more substitutions or splits. Use 4096 paths per arm/checkpoint
  for B/R/C with deterministic keyed seeds; check both halves.

Primary: multiclass Brier on **later** decisions (exclude first forecast
slot). Average slots per cutoff, cutoffs per match, then matches equally.
Require C minus each of A, B and R negative with negative 95% upper
endpoint, both halves negative, and negative excluding 2026. Paired
10,000 whole-match bootstrap resamples within season, seed 42. Report
immediate, all, equal-slot, death, by cutoff and distance descriptively.
Audit quota and adjacency, and compare sampled B with exact workload.
No change to defaults or tactical valuation from this historical test.

## Result: advance C to a remaining-runs experiment only

Plan `ee70ca1`. All three primary comparisons passed. The role-only
control accounts for most of the improvement over legal quota. Adding
spell and context features improved later assignments further, especially
from the ten-over cutoff. Lower summed multiclass Brier is better.

| Later decisions, C minus | Change [paired 95%] | Half 1 | Half 2 | Without 2026 |
| --- | ---: | ---: | ---: | ---: |
| A nominal | -.15832 [-.16371,-.15283] | -.15802 | -.15823 | -.16011 |
| B legal | -.14994 [-.15531,-.14449] | -.14996 | -.14998 | -.15175 |
| R role | -.01360 [-.01733,-.00986] | -.01366 | -.01356 | -.01410 |

| Population | Reached slots | A | B | R | C |
| --- | ---: | ---: | ---: | ---: | ---: |
| Later, equal matches | 15,257 | .95951 | .95113 | .81479 | .80119 |
| Later, equal slots | 15,257 | .94747 | .94130 | .82256 | .81139 |
| All | 17,030 | .95858 | .95096 | .81464 | .80020 |
| Immediate only | 1,773 | .94799 | .94370 | .79424 | .78164 |
| Death, including immediate | 8,747 | .96662 | .95861 | .81507 | .79615 |
| Later from 6 | 7,655 | .92686 | .92434 | .83113 | .83003 |
| Later from 10 | 5,278 | .95575 | .94830 | .82649 | .80201 |
| Later from 15 | 2,324 | .99641 | .98116 | .78576 | .77066 |

Equal-slot C-R was -.01117 [-.01415,-.00820]. The C-R intervals
included zero for immediate decisions and later slots from six. These
are descriptive splits, not additional model selection. Distances
1 through 14 are stored separately in the report (equal slots).

### Coverage and mechanics

592 fixtures; 592/591/590 forecasts at 6/10/15. Three of the last
group had only the next over to score. 118 unreached slots excluded;
4,756 reached assignments went to players unused at the cutoff, and
eight to players outside the reconstructed XI. Slots overlap across
forecasts; they are not independent events. One unavailable starter
was excluded from fitting, not removed from forecast scoring.

B samples tickets without replacement and rejects entire illegal
sequences. Mean absolute error vs exact expected bowler/phase counts
was .00605 overs. R/C sample only among eligible bowlers. The pool check
ensures more than four tickets before even the last choice, so no single
previous bowler can block the entire suffix. All simulated paths enforce
quota and blocking. Shared R/C uniforms, two 2,048-path halves. R uses
log prior total, phase and exact-over attempts, phase share and shrunk
phase rates. C adds use and spacing, including interactions with phase,
role and the fixed cutoff indicator of three wickets or scoring below
seven per over. No captain ID or future batter, run or wicket updates.

### 2018 final illustration

At ten completed overs (after Chahar's recall), C allocated 1.445
expected death overs to Bravo, 1.254 to Ngidi and .759 to Thakur.
The hypothetical Bravo-Ngidi-Bravo-Ngidi-Bravo finish appeared in
36/4,096 paths. The actual finish ended with Thakur instead. This is
not a pre-recall comparison or validation of any single combination.

### Reproduce and interpret

Run `python deployment.py` with the local IPL archive. `deployment.json`
stores C forecasts by `match:completed`, ordered by registry ID. Rows
start at the next over. Exhaustion includes players already out of quota.
Scores use A/B/R/C; changes use C-A/C-B/C-R, full sample then halves.
All forecasts assume the match continues through 20; scores measure
assignments on reached overs, not survival. The XI is reconstructed,
not independently timestamped or verified for bowling availability,
so even unlikely bowlers can receive mass. These are historical,
development-only results, not calibrated joint-sequence probabilities,
causal estimates, a winner-model change or evidence of runs saved.
