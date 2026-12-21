# Is the IPL high tail missing within-over dependence?

Development protocol before fitting. Reuse the 11,478 supported IPL overs,
592 fixtures, original training panel, seven classes, prior-year refits,
actor features and deterministic recursion of over-distribution. Reproduce
the pressure scores. Keep all choices fixed, no deployment.

Primary: mix two equally likely over-wide scoring environments, held fixed
throughout each simulated path. Perturb class probabilities p by
plus/minus a*p*(v-p.v), v=(0,1,2,4,6,0,1)/6. Each actor's starting
probabilities average to p. Estimate a in [0,1] by prior-year training
likelihood of the observed class sequences conditional on their actor
paths (no future test sequences); include a=0. Average the two unnormalized
team distributions before conditioning on retaining at most six illegals.
Require both 15+ Brier and CRPS paired 95% upper endpoints below zero
and smaller absolute 15+ calibration gap. Report 0-4, dismissal and
20+ calibration, by-innings residuals and fitted strengths. Equal over
calibration, equal fixture scores, 10,000 paired draws within year.

Secondary diagnostics: compare next-attempt log loss using the frozen
pressure model, a refit appending within-over legal balls, runs,
dismissals, updated chase requirement/rate and free hit, and a separate
refit appending previous attempt class alone. Reset at every over.
Use only observed earlier deliveries, not these diagnostics for an
over-start forecast. Report mixture sequential loss updating the hidden
environment from previous outcomes only. Conditional class scores, not
causal effects or proof of rhythm. Other leagues only if primary passes.
