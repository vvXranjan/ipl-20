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
