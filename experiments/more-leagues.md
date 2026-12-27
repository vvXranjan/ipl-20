# Does learning from other T20 leagues help?

Written and committed before any model was run on this data. Results are added below the line afterwards.

**New data.** Fourteen men's T20 leagues and men's T20 internationals from [Cricsheet](https://cricsheet.org), under the same Open Data Commons
Attribution License as the IPL data. `experiments/leagues_fetch.py` downloads and checks them. They are not stored in this repository.

**Why.** The last two experiments ran out of IPL matches: about 70 a season cannot prove a small gain, and every season to 2026 has been used
for testing. No version of this model has seen the other leagues.

**What is compared.** All designs share one engine, the live model's method: learn one ball, then play out the innings exactly.

- *Base:* that method with no extra information, trained on all leagues, each league measured against its own recent scoring.
- *Layers:* pace of the day, venue, team form, home ground, and players, defined as in [the last experiment](better-model.md).

Every year is predicted by models fitted on earlier years only. The final correction is fitted on forecasts made that way for earlier years.
Internationals between leading nations help rate players and learn single balls. They are not used for testing, because their teams are less evenly matched.

**Choosing.** Design matches: other leagues, 2014 to 2021. One design is chosen there.

**The chosen design replaces the live model only if both hold:**

1. *Fresh matches.* On other leagues from 2022 on, looked at once, it beats the base, with the 95% interval from resampling whole matches entirely below zero.
2. *The IPL itself.* It has lower log loss than the live model on all tested IPL seasons from 2014 and also on 2021 to 2026 alone, is not
   higher in either innings on all tested seasons, and has a calibration gap of at most 1.5 points in each innings or no worse than the live model's.

The IPL seasons have been seen before, so rule 2 is a safety check and not proof. Rule 1 is the proof. If no layer helps, the base itself, which is the
live method with more data, is the candidate, and it must pass rule 2 with the 95% interval on all tested IPL seasons entirely below zero.

IPL 2027 stays the final judge. The frozen model for it does not change.

---

# The design chosen on other leagues, 2014 to 2021

Committed before any fresh match or any IPL result was scored. 2,759 matches, log loss over both innings, lower is better.

| Design | Log loss | Change from base, 95% interval |
|---|---|---|
| Base: the live method, all leagues | 0.5228 | |
| + pace of the day | 0.5210 | -0.0018 (-0.0039 to +0.0002) |
| + venue | 0.5202 | -0.0026 (-0.0055 to +0.0001) |
| + players | 0.5125 | -0.0103 (-0.0141 to -0.0066) |
| **+ form: chosen** | **0.5100** | **-0.0128 (-0.0175 to -0.0080)** |
| + home ground | 0.5114 | -0.0114 (-0.0162 to -0.0067) |

**Settings** are those of the last experiment, unchanged: ratings, line-ups, pace and Elo form. Home ground is left out because it made things worse.

**A caution, written before the check.** Much of the gain comes from the Syed Mushtaq Ali Trophy (-0.0410), where strong and weak state sides meet.
In most other leagues it is smaller and uncertain, and in the Big Bash there was none. IPL teams are evenly matched, so expect less there.

**The engine was checked** against 20,000 simulated chases from each of three positions (largest gap 0.006), and its base forecasts for IPL 2013 and
2017 track the IPL-only engine closely (correlation 0.999).
