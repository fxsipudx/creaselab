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

## Current decisions

| Question | Finding |
| --- | --- |
| [Who should bat next, and when should they attack?](docs/research/batting-brain.md) | Next-batter and slow-start models passed a held-back exam. The order itself rarely matters by more than a run. |
| [Can the brain learn match-ups, form and wickets?](docs/research/over-brain-2.md) | Yes. Passed a held-back exam on 2024-26 for runs and wickets, including wickets in the IPL. |
| [What happens if this bowler bowls the next over?](docs/research/over-brain.md) | Passes on runs in the IPL and BBL, and is honest about size (slopes 1.02 and .97). Wickets pass in the BBL only. |
| [Do pitch reports predict the score?](docs/research/pitch-reports.md) | No: -4.0 [-26.5, +16.6] on 454 matches. A named score is a small lead. |
| [What facts can ball descriptions give?](docs/research/ball-facts.md) | 257,583 balls with control (90% right), shot, line and length. Control helps forecast batter dismissals, not runs. |
| [Does commentary help across every season?](docs/research/commentary-history.md) | No. +.0006 [-.0006, +.0017] on 612 matches. An apparent gain on runs vanished against a full scorecard baseline. |
| [Does written commentary hold what the market knows?](docs/research/commentary.md) | No. Real text did no better than text swapped between matches. The market seems to gain on v3 during the chase. |
| [What does the market see that we do not?](docs/research/market-gap.md) | About 30% of its disagreement with v3 comes true. Joint player ratings plus a market-taught correction: -.0066 pooled, but no gain in the IPL or BBL. Exploratory. |
| [Do mis-hits show what the scorecard hides?](docs/research/mis-hits.md) | No. Remaining-run error 21.51 to 21.49, interval across zero. More mis-hits went with slightly more runs later. |
| [Can one smooth model cover every ball?](docs/research/every-ball.md) | As accurate as v1 across 2,403 matches, not proven better. Neither clearly beats a run-rate rule. Live page only. |
| [Is the next scoreboard revision predictable out of year?](docs/research/forecast-consistency.md) | FAIL: augmented vs zero revision MSE -.000048, paired 95% [-.000386,+.000302], across 2,858 held-year transitions from 478 matches (2020-26). Keep v1. |
| [Is the one-over generative continuation consistent with the direct chase curve?](docs/research/continuation-check.md) | Across 394 IPL chases, scoreboard-v2 14-over direct vs dynamic over-15 continuation differed by .864 percentage points mean absolute. Starter proxy adds information; descriptive only. |
| [Does new offseason external style improve on established IPL history?](docs/research/offseason-bridge.md) | FAIL: E-B +.000085 [-.000871,+.001066] on 341 covered player-seasons (141 bowlers); E-C negative but the gate failed. Retain IPL-only history. |
| [Does external pre-debut bowling style predict IPL outcomes?](docs/research/component-bridge.md) | FAIL: D-B -.002974 [-.006410,+.000768] on 136 covered newcomers; D-C negative but primary unresolved. No promotion; E descriptive only. |
| [Do outcome components of 60 attempts forecast later matches?](docs/research/bowling-components.md) | Component weights beat intercepts and runs-wickets but not one common weight: C-S -.00043 [-.00095,+.00006] on 34,978 attempts. Gate failed; no adoption. |
| [How repeatable is early bowling performance?](docs/research/bowling-repeatability.md) | First 60 vs next 60: run r=.232, wicket r near zero on 467 complete records. Learned weighting beat role but not fixed shrinkage. |
| [Should external bowling rates transfer differently by league?](docs/research/league-bridge.md) | Separate slopes worsened early IPL MSE vs one shared slope (+.00307 across 136 covered entrants) and next-over MSE (+.0310). No new prior. |
| [Does preserving death-over order help?](docs/research/death-order.md) | No supported MSE gain for predicted slots or connected order. Connected ordered vs mean -.256 [-.644,+.132]. |
| [Can other leagues fill sparse IPL histories?](docs/research/death-order.md#limited-ipl-history-coverage-but-no-adoption) | Covered 365/604 starts; no reliable gain vs IPL-only performance. SMAT provided the broadest coverage. |
| [Does announced bowler performance add to role?](docs/research/announced-bowler.md) | Yes for next-over runs: MSE -.128 [-.206,-.053] across 8,221 IPL overs. Wicket gain unresolved. No action ranking. |
| [Would actual bowling assignments fix scoring?](docs/research/deployment-oracle.md) | No supported overall gain vs predicted deployment. After 15 both identity oracles improved on deployment but lost to the scoreboard. |
| [Does better deployment prediction improve remaining runs?](docs/research/deployment-runs.md) | No supported improvement on 1,773 IPL checkpoints. Behavioral vs role-only MSE +.236 [-2.217,+2.770]. No action pricing. |
| [Can we predict later bowling assignments?](docs/research/deployment.md) | Behavioral deployment beat role-only by .01360 Brier on 15,257 later slots. Test remaining-run value separately; no tactical ranking. |
| [Do legal rotations improve remaining-run forecasts?](docs/research/feasible-reserve.md) | No demonstrated gain over nominal quota (MSE +.186, 95% interval -.144 to +.519). Use rotation constraints for feasibility, not run prices. |
| [Does calibrating independent dismissal odds help?](docs/research/nested-hazard.md) | HK improved two-over 2+ loss vs K under both weightings but passed only 4/8 primary checks. Retrospective branch closed without promotion. |
| [IPL catch handoff and separate dismissal risk](docs/research/strike-hazard.md) | Pre-2022 entrant share moved from 86.47% to 60.12% vs 60.25% observed. Catch Brier did not beat a coin flip. Separate hazard failed advancement. |
| [Are simulated repeat-wicket opportunities excessive?](docs/research/state-occupancy.md) | No excess in the pooled point estimate. Within-state rates contribute +2.047 points, exposure -.287. Catch strike mismatches concentrate before IPL 2022. |
| [Do announced replacement profiles fix vacancy forecasts?](docs/research/vacancy.md) | Better broad wicket log loss, but inconclusive by match on the primary vacancy subset. Overall repeat frequency barely changed. |
| [Can two wicket intercepts fix continuation?](docs/research/hazard-calibration.md) | 2+ wicket rate fell from 14.11% to 13.33% vs 12.35% observed. Neither primary loss gate passed. |
| [Is repeat-wicket risk too high on observed states?](docs/research/post-wicket.md) | Yes: 5.50% vs 4.75% per exposed attempt. Timing, role and pressure adjustments worsened both primary losses. |
| [Where do excess two-wicket forecasts arise?](docs/research/repeat-wickets.md) | Conditional repeat frequency accounts for 1.65 of 1.76 excess percentage points. The gap persists within first-hit timing bands. |
| [Does the scoring environment persist across overs?](docs/research/two-over-persistence.md) | Sharing the tilt improved 25+ Brier versus independent tilts, but worsened CRPS versus the connected control. No adoption. |
| [Does connecting two overs improve forecasts?](docs/research/two-over.md) | IPL: better run CRPS against both controls, but only three of six gates passed. Better starter selection did not reliably improve runs. Research only. |
| [Can waiting batters improve remaining-run forecasts?](docs/research/remaining-depth.md) | No clear improvement across 5,910 IPL checkpoints. The final replay cannot distinguish the two batters' wicket costs. |
| [Can we preserve chase forecasts while correcting first innings?](docs/research/innings-split.md) | All 5,361 chases unchanged. First-innings 15+ frequency closer, but both primary score gains inconclusive. |
| [Can first-innings par close the IPL scoring gap?](docs/research/first-par.md) | Environment features closed 68% of the marginal 15+ gap, but neither primary score passed. The full refit hurt chases. |
| [Do simulated delivery updates improve pre-over forecasts?](docs/research/dynamic-over.md) | IPL beat both comparators on CRPS and 15+ Brier, but overpredicted quiet overs. No other league passed. |
| [Are deliveries within an over independent?](docs/research/over-dependence.md) | A shared scoring environment improved IPL distribution scores but overpredicted quiet overs. Updated state helped next-attempt forecasts. |
| [Can pressure improve next-over distributions?](docs/research/over-distribution.md) | IPL passed both scores. The model underpredicted 15+ overs in four leagues. Research only. |
| [Do players respond differently to match state?](docs/research/state-response.md) | Richer shared state helped run forecasts. Individual state histories worsened pooled dismissal loss. No promotion. |
| [Do phase and strike improve over scenarios?](docs/research/phase-strike.md) | Opening strike improved individual predictions; phase residuals worsened pooled team run MSE. No rotation valuation. |
| [What might happen if this bowler faces this batting pair?](docs/research/over-scenarios.md) | Player histories improved both team endpoints in IPL and CPL. Direct encounters failed in all five leagues. |
| [Does role by situation predict captain choices?](docs/research/captain-context.md) | Five-league selection loss improved; no clear runs advantage for surprise picks. Research only. |
| [How closely did 2018 CSK match the tactical engine?](docs/research/csk-2018.md) | 90 exact bowlers and 25 additional OTHER hits in 221 calls. Chahar's fourth over surprised the model in both playoffs. |
| [Does time-aware wicket feedback improve runs?](docs/research/wicket-feedback.md) | No reliable improvement. Retrospective IPL player-model selection is closed; prioritize prospective benchmarking. |
| [Does player style predict first-innings spread?](docs/research/dispersion.md) | Fixed-mean CRPS gain was negligible and reversed without 2026. No promotion. |
| [Does opportunity times ability improve first innings?](docs/research/contribution.md) | Modest wicket improvement; no reliable run gain. Direct sum does not advance to winners. |
| [What improved delivery forecasts?](docs/research/ability-ablation.md) | The component representation beat a pooled, context-matched scalar in all nine seasons. No winner test. |
| [Does component shrinkage improve IPL delivery forecasts?](docs/research/component-ability.md) | Both component packages beat scalar ratings. Estimated shrinkage slightly lost to fixed shrinkage. No promotion. |
| [Can we constrain bowling opportunities?](docs/research/bowling-projection.md) | KL projection respected marginal quotas and improved historical share and count scores. No winner test. |
| [Can we forecast starter opportunity?](docs/research/opportunity.md) | Relative ranks improved phase shares but not materially the ball counts. Bowling totals often exceeded 24. |
| [Which player rates repeat?](docs/research/player-persistence.md) | Bowling boundary suppression repeated more than credited wickets in six archives. This is not a half-life estimate. |
| [Which in-play model?](SCOREBOARD_V2.md) | Keep frozen v1. The simpler revision improved early calibration but lost on pooled loss. |
| [Does rescaling resources help?](docs/research/resource-level.md) | Lower run RMSE and winner loss, but most of the winner gain came from 2026. No promotion. |
| [Do era-adjusted player ratings help?](docs/research/era-ratings.md) | Context decay reduced recent scoring bias but slightly worsened delivery forecasts. Keep existing ratings. |
| [Do bowling quotas help?](BOWLING.md) | No reliable IPL winner improvement from the tested reserve features. |
| [Can we anticipate the next bowler?](NEXT_OVER.md) | Better selection forecasts in five leagues, little improvement in runs or wickets. |
| [Do physical matchups transfer?](TRACKING_RESEARCH.md) | The high-pace interaction did not beat its shuffled control in first IPL meetings. |

## Study archive

Run all examples from the repository root. Keep failed studies for
replication; they are not dependencies of the live ledger.

- [In-play models and conditions](docs/research/in-play.md)
- [Batting depth and progression](docs/research/batting.md)
- [Delivery sequences and shot control](docs/research/delivery.md)
- [Pre-match ratings and timing](docs/research/pre-match.md)
- [Simulation, chases and venues](docs/research/simulation.md)
- [Matchups and player profiles](docs/research/matchups.md)
- [Team strength, markets and squads](docs/research/teams.md)
- [Innings forecasts, player transfer and resources](docs/research/innings.md)
