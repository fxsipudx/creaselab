# Can pressure improve an over distribution?

Development protocol before scoring. Use the supported phase-strike panel
and its annual, strictly prior-year fits. IPL primary; replicate unchanged
in BBL, CPL, PSL and SMAT. Reuse fixed B2 pre-day component vectors. Compare
two seven-class multinomial logits (standardized C=.01): over, innings,
wickets, score rate, batter experience and components, versus the same
plus required pace, runs needed, state-response cells, recent over totals
and wicket interactions. Freeze covariates at over entry per actor, with
zero exposure and neutral ability for incoming batters. Model the starter
through the over. Score delivery log loss with the recorded pre-attempt
striker; never use future strike for the over forecast.

Illegal takes priority over dismissal, then off-bat four/six, then legal
team 0, 1, other running. Split classes into events by training frequencies,
retaining actual run amounts, wicket end and extra type. Approximate end
changes by running parity. Condition free hits on permitted dismissals.
Sum paths through six legal balls, victory or all out; report omitted
mass beyond six illegal attempts, not a simulation. Mix uncertain initial
strike equally. Primary output is joint team runs and wickets, with
individual first moments and dismissal marginals, not a four-way joint.

Require lower team CRPS and seven-class log loss with paired 95% upper
endpoints below zero (10,000 fixture draws within league-year, equal
matches). Report per-over calibration, Brier and binary log loss for
15+, <=4 and any dismissal. Check under-pace risk on chases. Report
whole-over scoring latency separately from fitting. No tuning, live
promotion, causal claims or claim of exact cricket mechanics.
