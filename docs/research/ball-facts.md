# Facts from ball descriptions

ESPN's description of each ball was turned into fields for 257,583 deliveries:
IPL 2015-26 and BBL 2018-26. No language model is used. Files stay local in
`leap-results/ballfacts.pkl`; the text is not published.

Length, line, shot and control come from a text classifier trained on the
project's tagged balls. Speed, slower balls, googlies, yorkers, bouncers,
beaten, edges, drops, misfields, swing, turn and injuries come from patterns.

**Accuracy.** Trained on 2018-22, tested on 2023-24 IPL balls:

| Field | Right | Most common guess | Surest 60% |
| --- | ---: | ---: | ---: |
| In control | 90% | 73% | 97% |
| Shot | 56% | 15% | 70% |
| Line | 60% | 49% | 67% |
| Length | 54% | 37% | 60% |

The two human tag sources also disagree often on length. BBL accuracy is
untested, because no BBL tags exist. Named deliveries are biased towards balls
worth describing, so "not mentioned" does not mean "did not happen".

**What repeats.** Season to season in the IPL, a batter's mis-hit rate
correlates .58 and runs per ball .43 (402 pairs of 100 or more balls).

**Next-season forecasts, 2020-26.** Adding control to past runs and wickets:

| | Spread explained | Gain, points |
| --- | --- | --- |
| Batter dismissals | 14.7% to 17.8% | +3.1 [+0.2, +5.9] |
| Batter runs per ball | 15.7% to 14.1% | -1.6 [-2.8, -0.4] |
| Bowler dismissals | -0.7% to 1.1% | +1.8 [-0.2, +3.9] |

So control belongs in the wicket half of a player rating, not the runs half.

**Use.** Player pages and live description. For live use the classifier must be
rebuilt without match-day text and checked on BBL balls by hand.
