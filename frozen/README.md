# Frozen models

`2027.json` is the complete win-probability model as it stood on 27 December 2026, before any ball of IPL 2027. It learned from
1,243 matches up to 31 May 2026. The season grades it, and the result goes on the site's Model page whether it is good or bad.

**Rules, set in advance**

1. The file never changes. A test holds its SHA-256 fingerprint, and another holds the odds it gives in eight example situations, so neither
   the numbers nor the code around them can drift unnoticed.
2. Every IPL 2027 match with a winner in normal play is graded. D/L matches, ties and matches without a result are not, as in every other test here.
3. The measure is log loss over every ball of both innings. Lower is better.
4. It is compared with logistic regression and a constant guess, both frozen in the same file on the same day.
5. After the final, the model has **beaten** logistic regression only if the 95% interval of the difference, from resampling whole matches,
   lies entirely on its side. If it is ahead but the interval includes zero, the page says it could be chance. If it is behind, the page says so.

**What still moves.** The odds use the average first innings of the previous 60 matches, which is part of the model and keeps updating during
the season. Nothing else is learned from 2027. The odds shown in match replays come from the live model, which does retrain, so they can differ.

**What to expect.** One season is about 74 matches. The model's past lead over logistic regression was small, so a clear verdict in either
direction is unlikely.

To freeze a model for a later season, run `pipeline/train.py`, then `pipeline/freeze.py 2028`, before that season starts, and add its fingerprint to
`tests/run.py`. It refuses if the season has begun or the file exists.
