# Does knowing the players improve the odds?

Written and committed before any result was seen. Results are added below the line afterwards.

**Question.** The model treats every batter and bowler as average. Does adding their skill predict match winners better?

**Ratings.** For every ball, compare what happened with what was usual for that over and innings at the time. A batter's value
is runs above usual minus 6 for each dismissal above usual; a bowler's is the reverse. Older balls count less, and players with
few balls are pulled towards what is normal for their batting position (batters) or towards average (bowlers).
A rating used in a match comes only from earlier matches.

**Use in the model.** The ball-by-ball calculation is unchanged. Its calibration step gains inputs for the batters at the crease
and still to come, the bowlers' remaining overs and, in the first innings, the chase to follow. Who is still to bat or
bowl is estimated from the team list and past habits, never from what happened later in the match.

**Tuning.** Two settings, how fast old balls fade (1, 2 or 4 years) and how hard small samples are pulled in (60, 120 or 240 balls),
are chosen on 2013 to 2018 only, by log loss over both innings.

**Test.** 2019 to 2026, each season predicted from earlier seasons only, looked at once with the chosen settings.

**Keep it only if all of these hold on 2019 to 2026:**

1. Log loss over both innings is lower, and the 95% interval from resampling whole matches lies entirely below zero.
2. Log loss is not higher in either innings taken alone.
3. The calibration gap is at most 1.5 points in each innings.

Batters only and bowlers only are also reported, for information. They cannot rescue a failed test.

**Known limits.** From 2023 the published team lists include the substitute who was used, which is not known at the toss.
The current model was itself developed while looking at some of these seasons, so both models share that advantage.
