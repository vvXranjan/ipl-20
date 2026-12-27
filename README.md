# Season Twenty

[![CI](https://github.com/vvXranjan/ipl-20/actions/workflows/ci.yml/badge.svg)](https://github.com/vvXranjan/ipl-20/actions/workflows/ci.yml)

The Indian Premier League plays its twentieth season in 2027. This project turns every ball so far into an interactive
site: **1,243 matches and 295,732 recorded deliveries** up to 31 May 2026, with a win-probability model built for the job
and tested on seasons it had never seen. It is built to keep itself up to date as new seasons are played.

**[Open the live site](https://vvxranjan.github.io/ipl-20/)** · **[Read the one-page case study](docs/case-study.md)**

[![Every ball of nineteen seasons as one picture](docs/story.jpg)](https://vvxranjan.github.io/ipl-20/)

| Page | What you can do |
|---|---|
| **Story** | See every ball as one picture, or only one team's in its own colours, then how scoring, chasing, the toss and player value changed, and a 2027 forecast |
| **Matches** | Replay any match ball by ball in both teams' colours, or jump to the next big moment |
| **Players** | Compare any two players, with ratings adjusted for era |
| **Teams** | Rewind the league to any season, or switch between all 15 franchises: rise and fall, seasons, best players, rivalries, records |
| **Model** | Read how the model works, how it was tested and what it does not know |

| | |
|---|---|
| ![Match replay](docs/replay.jpg) | ![Team page](docs/team.jpg) |

## The model

Many match situations are too rare to learn from results: only one match in the data looks like needing 17 with the last
pair in and 29 balls left. There are, however, 295,000 examples of what a single ball does. So the model has three steps:

1. **Learn one ball.** A multinomial logistic model gives the chance of each outcome from wickets, balls left and required rate.
2. **Play out the rest exactly.** Dynamic programming works back from the last ball through every score. No random simulation.
3. **Stay current.** The average simulated innings is anchored to the last 60 matches, and a four-parameter calibration is applied per innings.

Each season from 2013 to 2026 was predicted using only earlier seasons (884 matches). Lower is better:

| Model | Log loss, first innings | Log loss, chase | Calibration gap, chase |
|---|---|---|---|
| **Ball by ball (used)** | **0.639** | **0.429** | **0.6 pts** |
| Logistic regression | 0.639 | 0.434 | 0.8 pts |
| Boosted trees | 0.641 | 0.437 | 1.2 pts |
| Constant guess | 0.690 | 0.693 | 0.4 pts |

**What to be sceptical about.** The lead over logistic regression is small, and in the first innings it could be chance.
The 60-match rule was added after seeing 2024 to 2026 results, so those seasons are not a clean test; IPL 2027 will be.
The model does not know who is batting, who has overs left, the pitch, the dew or team strength. D/L matches have no odds.

**What was tried and dropped.** Adding batter and bowler skill sounds like an obvious win. The pass mark was
[written down and committed first](experiments/player-skill.md), and on the 528 matches of 2019 to 2026 it did not help: log loss
went from 0.523 to 0.526. The simpler model stayed.

A [larger rebuild](experiments/better-model.md) followed: an exact calculation for each match with venue, pace of the day, team form, home ground
and players. The best version won on 2013 to 2020 (0.540 against 0.554), then lost its one check on 2021 to 2026 (0.532 against 0.519). It was dropped too.

Then came [14 other T20 leagues and internationals](experiments/more-leagues.md), about 6,800 more matches. Learning from players, venue and form
clearly helped on 2,315 fresh matches from other leagues (0.496 against 0.506), but not on the IPL (0.537 against 0.536). By the rule set in advance, the live model stayed.

**Graded in public.** The model was [frozen on 27 December 2026](frozen/README.md), with its rules, before any ball of IPL 2027. Each
2027 match with a normal result will grade it against two simpler models frozen the same day, on the
[Model page](https://vvxranjan.github.io/ipl-20/model.html), whether the result is good or bad. A
[challenger](frozen/README.md#the-challenger) that also knows the players, venue and team form was frozen the same day, and is graded on the same matches.

## Staying up to date

Nothing on the site is tied to nineteen seasons. A scheduled GitHub Actions job checks Cricsheet every day, and four times
a day from March to June. When there are new matches it:

1. refuses the download if it is broken or matches have gone missing,
2. retrains the model and rebuilds every page, chart and rating,
3. rewrites the text from the data, so a headline changes when the numbers stop supporting it,
4. runs the tests, then publishes. If anything fails, the live site stays as it was.

During a season the home page gains a section with the league table, latest results and leading players. A new season joins
the season-by-season charts after 20 full first innings. New teams get a page automatically; a *renamed* team needs one
line in `pipeline/load.py`, and the job prints a warning when it sees a name it does not know. This is not a live score:
results appear after Cricsheet publishes them. The figures in this README are from the snapshot stored in this repository.

## Engineering

Python does the analysis ahead of time and writes compact files. The site is plain HTML, CSS and JavaScript modules with
hand-written SVG and canvas charts: no framework, no build step, no backend, no cookies and no tracking.

```
data/ipl_json.zip    original Cricsheet archive (snapshot)
pipeline/fetch.py    gets and checks the newest archive
pipeline/load.py     one row per delivery, franchise and venue names merged
pipeline/ballsim.py  the win-probability model
pipeline/model.py    baselines and evaluation metrics
pipeline/freeze.py   stores the model before a season; scorecard.py grades it, and challenger.py runs its rival
pipeline/train.py    rolling evaluation, then odds for every past ball
pipeline/build.py    ratings, forecast and site/data
pipeline/copy_text.py  sentences and headlines written from the data
site/                the static site
serve.py             small local server
frozen/              the two frozen models and the grading rules
experiments/         ideas tested against a rule set in advance, kept or not
tests/               the suites below
```

Every push runs these on GitHub Actions, and the site can deploy only if all of them pass:

| Suite | What it checks |
|---|---|
| `tests/run.py` | Headline numbers, records and season tables, recomputed from raw files without using pipeline code |
| `tests/model_test.py` | Rules the odds must obey over every reachable score, including scoring levels never seen |
| `tests/reproduce.py` | A rebuild from raw data gives the committed files, within a small tolerance for model outputs |
| `tests/security.py` | Bad downloads, Content Security Policy, no text-to-code paths, no secrets, path traversal and malformed requests |
| `tests/simulate.py` | Builds the whole site as it would look early in 2027, midway with an unknown team, and in 2028 |
| `tests/browser.py` | Chromium and Firefox on Linux and Windows, Edge on Windows, WebKit (Safari's engine) on Linux |
| CodeQL | Static security analysis of the JavaScript, Python and workflow files |

A separate workflow can repeat the data, security and WebKit checks on a Mac. It is started by hand, because GitHub's Mac
machines are not always available.

The browser suite covers six screen sizes, emulated iPhones, iPads and Android devices, every team, all ties, washouts and
D/L matches, hostile URLs, tampered data, failed and dropped downloads, keyboard-only use and random clicking. Phones are
emulated, not physical. Very old browsers get a message instead of a blank page.

## Run it

You need Python 3.9 or newer. Nothing to install.

```
git clone https://github.com/vvXranjan/ipl-20.git
cd ipl-20
python3 serve.py          # Windows: py serve.py
```

Or double-click `start.command` on a Mac or `start.bat` on Windows. To rebuild the data and run the tests:

```
python3 -m venv .venv && .venv/bin/pip install -r pipeline/requirements.txt
.venv/bin/python pipeline/train.py      # about 90 seconds on a laptop
.venv/bin/python pipeline/build.py
python3 tests/run.py && python3 tests/security.py && .venv/bin/python tests/model_test.py
```

The pinned packages are tested on Python 3.9. The browser suite has its own setup, described at the top of `tests/browser.py`.

## Sources

- **Match data:** [Cricsheet](https://cricsheet.org), matches to 31 May 2026, under the
  [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/). See [the data notice](data/LICENSE-DATA.md).
- **Typeface:** [Archivo](https://fonts.google.com/specimen/Archivo), served by Google Fonts.
- **Libraries:** [NumPy](https://numpy.org) and [scikit-learn](https://scikit-learn.org) for the analysis,
  [Playwright](https://playwright.dev) for browser tests.

All ratings, odds and forecasts are this project's own calculations. Matches abandoned without a ball are not in the data,
and super-over wins count as wins. This is an independent fan project, not affiliated with the IPL, the BCCI or any franchise.
