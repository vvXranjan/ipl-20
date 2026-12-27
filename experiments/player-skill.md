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

---

# Result: it failed, so the live model does not use it

Settings chosen on 2013 to 2018: a four-year fade and a pull of 120 balls. There, skill improved log loss from 0.5580 to 0.5564.
On the 528 matches of 2019 to 2026 the gain did not carry over. Lower is better:

| 2019 to 2026 | Live model | With skill | Change, 95% interval |
|---|---|---|---|
| Both innings | **0.5231** | 0.5259 | +0.0029 (-0.0005 to +0.0065) |
| First innings | **0.6268** | 0.6298 | +0.0030 (-0.0016 to +0.0075) |
| Chase | **0.4121** | 0.4149 | +0.0027 (-0.0013 to +0.0071) |
| Both innings, batters only | **0.5231** | 0.5252 | +0.0021 (-0.0003 to +0.0047) |
| Both innings, bowlers only | **0.5231** | 0.5239 | +0.0008 (-0.0016 to +0.0033) |

All three rules failed. On rule 3, the chase calibration gap rose from 1.6 to 2.0 points, above the 1.5 allowed
(the live model is above it on these seasons too). The intervals include zero, so this shows no gain, not proven harm.

**It was not a broken rating.** In a side check on 2013 to 2018, a batter's rating before the match predicted the value of their next
ball (slope 0.95, standard error 0.05), and so did a bowler's (0.51, 0.07). The script also asserts that no input uses a later ball.

**Likely reasons, not proven.** A match gives one result, so a few hundred matches are little to learn four or six extra weights from. And a
batter's rating includes what is normal for the batting position, which overlaps with the wickets the model already counts.

**What next.** These test seasons have now been looked at, so a second design tuned on them would not be a fair test. A new version
should be fixed before IPL 2027 and judged on that season.

Reproduce with `.venv/bin/python experiments/player_skill.py`.
