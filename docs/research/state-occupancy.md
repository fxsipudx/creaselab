# Does the connected engine visit the wrong post-wicket states?

Before tracing: unmodified IPL two-over E, 11,000 windows, same seeds,
8,192 paths and accepted-path normalization per window. No entrants or
second bowler from the archive in simulation. Require all six scores
and any/2+ rates to reproduce within 1e-9. Historical counts must match
5,325 hits, 5,024 with a next attempt, 28,572 exposed attempts and 1,358
repeats. No conditioning the denominator on survival or observing over two.

Each attempt with exactly one prior dismissal in the window is exposed,
including the second dismissal. Group by scheduled position (1-3, 4-6,
7-9, 10-12), incoming vs surviving striker, and pressure (first innings,
chase below 12 required per over, chase >=12). Illegal attempts occupy
the pending legal position. For each cell let m be exposed attempts per
original window, h repeat events / attempts. Sum m*h to recover P(2+).
Use symmetric midpoint differences to allocate the simulated minus actual
gap to exposure and within-cell rate. Keep one-sided cells as an explicit
unmatched residual, never invent a hazard. Primary question: is the
within-cell term larger than exposure (paired lower endpoint of difference
positive)? Report both components, unmatched mass, both simulation halves,
innings splits and a sensitivity with exact pending position. Paired
whole-match percentile bootstrap within year (10,000 draws, seed 42);
rebuild cell ratios each draw. This is accounting, not a causal split:
early repeats themselves remove later exposures.

Also compare first-hit position, immediate next striker, remaining legal
balls and required rate at the hit, original-pair survival after six and
twelve legal balls or absorption, and over-two selection (reach, OTHER,
top predicted candidate share and observed frequency, conditional on
reaching after one wicket). Report in-sample diagnostics, not promotion.
