# Season Twenty: a case study

**[Live site](https://vvxranjan.github.io/ipl-20/)** · [Code](https://github.com/vvXranjan/ipl-20)

*A site that replays every IPL match with ball-by-ball win odds, retrains itself as new matches are played, and tests its own model in public.
Built by vvXranjan with Claude Code, an AI coding assistant.*

## The problem

The IPL plays its twentieth season in 2027. Ball-by-ball records of the first nineteen are public: 1,243 matches and 295,732 deliveries.
The aim was to turn them into something a fan enjoys and a data scientist trusts, and to keep it current without anyone looking after it.

## The hard part: moments that almost never happen

The first version learned directly from match results, using boosted trees. It gave Kolkata a 97% chance with one wicket left in a match
they lost. It had hardly ever seen that situation, and more tuning would not create more examples.

So the question changed. Matches are few, but balls are many. The model now learns what **one ball** does, then works out the rest of the
innings exactly with dynamic programming. Rare situations are built from common ones.

## What the testing showed

Each season from 2013 to 2026 was predicted using only earlier seasons, 884 matches in all. Log loss measures how good the odds are; lower is better.

| | First innings | Chase |
|---|---|---|
| **This model** | **0.639** | **0.429** |
| Logistic regression | 0.639 | 0.434 |
| Boosted trees | 0.641 | 0.437 |

In chases the lead is small but holds up when matches are resampled. In the first innings it is a tie.

## Three decisions that mattered

1. **Fixing drift, and admitting the cost.** Scoring jumped after 2023 and the model fell behind. Tying it to the last 60 matches cut its chase
   calibration gap from 4.2 to 0.6 points. But the rule was added after seeing those seasons, so they no longer count as a clean test.
2. **Dropping a good idea.** Adding batter and bowler skill seemed an obvious win. The pass mark was
   [committed before the test](../experiments/player-skill.md). On 528 matches it went from 0.523 to 0.526, slightly worse, so it was left out. A
   [bigger rebuild](../experiments/better-model.md) with venue, form and home ground won on older seasons, then clearly lost on recent ones. It was dropped as well.
   With [about 6,800 matches from other T20 cricket](../experiments/more-leagues.md), the same ideas were proven on fresh matches elsewhere, but still did not beat the live model on the IPL.
3. **Setting a test nobody can adjust.** The model was [frozen in December 2026](../frozen/README.md). IPL 2027 will grade it on the site, good or bad,
   beside a challenger that did better in other leagues.

## Making it dependable

A scheduled job checks for new matches, retrains, rewrites the text from the data, tests the result and publishes. If any step fails, the
live site stays as it was. The tests recompute headline numbers independently, open the site in Chromium, Edge, Firefox and WebKit, and
build it as it would look in 2027 and 2028. One of those simulated seasons exposed a check that would have blocked real updates mid-season.

## Limits, and what is next

The model does not know the players, the pitch or the dew. One season is only about 74 matches, so 2027 may not give a clear verdict. A new
player model would have to be frozen before the season to get a fair test.

**Built with** Python, NumPy, scikit-learn, plain JavaScript and GitHub Actions. **Data:** [Cricsheet](https://cricsheet.org).
