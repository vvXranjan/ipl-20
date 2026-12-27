# Can the model be made clearly better?

Written and committed before any result was seen. Results are added below the line afterwards.

**Design seasons: 2013 to 2020.** Every choice (inputs, settings, what to combine) is made here, each season predicted from earlier ones only.
**Check seasons: 2021 to 2026.** Looked at once, with the one design chosen above.

**Ideas to try**

1. A better one-ball model: finer effects by over, more weight on recent seasons, venue, and the batter and bowler on that ball.
   Judged first on how well it predicts single balls, where there are far more examples than matches.
2. A shared "pace of the day": let the odds learn from the innings so far whether today is a high- or low-scoring day.
3. Venue and team strength before the match, and blending with the simpler models.

**The new design replaces the live model only if, on 2021 to 2026:**

1. log loss over both innings is lower and the 95% interval from resampling whole matches is entirely below zero,
2. log loss is not higher in either innings alone,
3. the calibration gap in each innings is at most 1.5 points, or no worse than the live model's on the same balls.

**Known limits.** The live model, and the failed player test, were developed while looking at some of the check seasons, so they are not
untouched. The comparison is fair to the live model, which had that advantage. The untouched test is IPL 2027: whatever happens here,
the frozen 2027 model stays as it is, and a new design would be frozen beside it.

---

# The design chosen on 2013 to 2020

Committed before the check seasons were scored with it. Log loss over both innings on the 469 design matches; the live model scores 0.5535.

| Design | Log loss | Change from live model, 95% interval |
|---|---|---|
| Rebuilt engine, no new information | 0.5519 | -0.0016 (-0.0046 to +0.0006) |
| + pace of the day | 0.5511 | -0.0023 (-0.0078 to +0.0025) |
| + venue | 0.5481 | -0.0054 (-0.0128 to +0.0013) |
| **+ form and home ground: chosen** | **0.5401** | **-0.0133 (-0.0265 to -0.0000)** |
| the same, + players expected to bat and bowl | 0.5429 | -0.0105 (-0.0256 to +0.0046) |
| the same, + the actual pair and overs left | 0.5426 | -0.0109 (-0.0260 to +0.0042) |

These margins flatter the winner, because it was picked for having the best one. That is what the check seasons are for.

**Fixed settings.** Venue: how often each outcome happened there against what was expected, fading by half every 5 years and pulled towards average
by 1,500 balls. Pace: five levels from -0.3 to 0.3, with spread and carry-over between innings fitted on earlier seasons. Form: an Elo rating
with step 0.12, keeping 60% between seasons. Home: a side is at home if over 30% of its earlier matches were in that city. Form and home get one
weight each, shared by both innings and fading as the match goes on. The final correction is fitted on all earlier seasons.

**Tried and dropped on the design seasons:** finer effects by over, more weight on recent seasons, boosted trees, how often sides chase well at a
venue, blending with logistic regression. Knowing the batter and bowler does predict single balls clearly better, but not who wins.

**A fault found on the way.** The first rebuild looked much worse than the live model. Rescaling its inputs had let the scoring-level effect
run wild in 2015, when scores passed anything it had trained on. Those numbers were thrown away and everything was rerun.
