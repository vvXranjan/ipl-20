"""Every sentence on the site that depends on the data, written from the data.

A headline is only used while the numbers support it, so new matches can change the wording.
build.py writes the result into elements marked data-t="..." in site/*.html.
"""
import html, os, re

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()
IRREGULAR = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
FULL = {"V Kohli": "Virat Kohli", "RG Sharma": "Rohit Sharma", "CH Gayle": "Chris Gayle", "AB de Villiers": "AB de Villiers", "DA Warner": "David Warner", "AD Russell": "Andre Russell"}
# Reported dates, shown only while that season is still to come.
REPORTED = {2027: "IPL 2027 is reported to run from 27 March to 30 May."}


def word(n):
    if n < 20: return ONES[n]
    return TENS[n // 10] + (f"-{ONES[n % 10]}" if n % 10 else "") if n < 100 else str(n)
def nth_word(n):
    head, dash, last = word(n).rpartition("-")
    return head + dash + (IRREGULAR.get(last) or (last[:-1] + "ieth" if last.endswith("y") else last + "th"))
def nth(n): return f"{n}{'th' if n % 100 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
def num(v): return f"{v:,.1f}".rstrip("0").rstrip(".") if v % 1 else f"{int(v):,}"
def names(xs): return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
def times(n): return {1: "once", 2: "twice"}.get(n, f"{word(n)} times")
full = lambda n: FULL.get(n, n)


def write(story, meta, extra):
    S, a, z, T = story["seasons"], story["seasons"][0], story["seasons"][-1], {}
    done, live = [s for s in S if s["done"]], meta["live"]
    n_done, last = meta["completed"], meta["seasons"][-1]
    now = f"{z['y']}" if z["done"] else f"{z['y']} so far"
    nxt = n_done + 1

    T["hero.h"] = f"Every ball of {word(n_done)} seasons, " + (f"and the {nth_word(nxt)} so far" if live else f"before the {nth_word(nxt)}")
    T["hero.p"] = (f"Each column is a match, from 2008 on the left to {last} on the right. Read down it for 120 balls of one innings, then 120 of the reply. "
                   f"The bright marks are sixes: {a['sixes'] / a['matches']:.1f} a match in 2008, {z['sixes'] / z['matches']:.1f} in {now}.")

    v, o8 = z["overs"][1], a["overs"]
    near = min(range(20), key=lambda i: abs(o8[i] - v)); reach = next((i for i in range(20) if round(o8[i], 1) >= round(v, 1)), None)
    T["heat.h"] = "The second over now outscores every over of 2008" if v > max(o8) + .15 else f"The second over now scores like the {nth_word(near + 1)} used to"
    tail = " The powerplay stopped being a platform and became the attack."
    T["heat.p"] = (f"No over in 2008 averaged {v:.1f} runs. In {now}, over two does.{tail}" if reach is None
                   else f"In 2008, teams reached {v:.1f} runs an over only at the death. By {z['y']} they were there by over two.{tail}" if reach >= 15
                   else f"In 2008, teams first reached {v:.1f} runs an over in over {reach + 1}. By {z['y']} they were there by over two.")

    m = z["median"]
    T["totals.h"] = ("Two hundred used to win matches. Now it is the median." if 195 <= m <= 208 else "Two hundred used to win matches. Now it is below par." if m > 208
                     else f"The usual first innings has gone from {num(a['median'])} to {num(m)}")
    e, l = story["defend180"]["early"], story["defend180"]["late"]
    p = (e["k"] + l["k"]) / (e["n"] + l["n"]); gap = (e["k"] / e["n"] - l["k"] / l["n"]) / max(1e-9, (p * (1 - p) * (1 / e["n"] + 1 / l["n"])) ** .5)
    verdict = ("That is a bigger drop than chance usually produces." if gap > 1.96 else "There is no sign that it has become harder." if gap <= 0
               else "That gap is suggestive, but the recent sample is small." if l["n"] < 120 else "That gap could still be chance.")
    T["totals.p"] = (f"Half of all full first innings in {now} reached {num(m)} or more. In 2009, one innings all season got to 200. "
                     f"Defending 180 to 199 worked {e['k']} times in {e['n']} up to 2022, and {l['k']} times in {l['n']} since. {verdict}")

    s0, s1 = extra["sr5"][a["y"]], extra["sr5"][z["y"]]; quick = s1 - s0 >= 20
    T["settle.h"] = "Nobody plays themselves in any more" if quick else "Batters still take a few balls to settle"
    T["settle.p"] = f"A batter in {now} strikes at {s1:.0f} over their first five balls. In 2008 that was {s0:.0f}." + (" The careful start, once the mark of a good innings, has almost disappeared." if quick else "")
    T["bps.a"], T["bps.b"], T["bps.bl"] = f"{a['bps']:.1f}", f"{z['bps']:.1f}", f"balls faced per six in {now}"
    T["calc.p"] = f"Set up a chase. The model plays the same situation in the scoring conditions of all {word(len(S))} seasons."

    V = story["volume"]; top, two = V[0], V[1]; best = story["boards"]["true"][0]; second = story["boards"]["true"][1]
    T["value.h"] = "Most runs is not the same as most value" if top["rank"] > 1 else "The leading run scorer is also the most valuable"
    clear = best["v"][6] >= 1.2 * second["v"][6]
    T["value.p"] = (f"{full(top['n'])} has {top['runs']:,} IPL runs, {top['runs'] - two['runs']:,} more than anyone else. Measured against what an average batter made from the same balls, "
                    f"in the same over of the same season, that ranks {nth(top['rank'])} of {top['of']}." + (f" {full(best['n'])} leads{' by a distance' if clear else ''}." if top["rank"] > 1 else ""))

    t = story["toss"]; coin = t["all"]["lo"] <= 50 <= t["all"]["hi"]
    T["toss.h"] = "The toss matters less than the choice after it" if t["field"]["p"] - t["bat"]["p"] >= 3 else "The toss barely matters, and nor does the choice"
    T["toss.p"] = (f"Toss winners have won {t['all']['p']}% of matches, which is {'indistinguishable from a coin flip' if coin else 'a small edge over a coin flip'}. "
                   f"Captains who chose to field won {t['field']['p']}%, and those who chose to bat won {t['bat']['p']}%.")

    f = story["forecast"]; F = f"Season {word(f['number'])}"
    how = {"half": "carries half of the recent trend forward", "trend": "carries the recent trend forward", "last": "repeats last season"}[f["method"]]
    played = next((s for s in S if s["y"] == f["y"]), None)
    T["fc.h"] = f"{F}: forecast {f['mid']}, so far {played['first']:.0f}" if played else f"{F}: expect a first innings near {f['mid']}"
    T["fc.p"] = f"The forecast range is {f['lo']} to {f['hi']}. The method {how}, and was the best of three simple methods when each was asked to predict every season since 2013 in advance."
    miss = f"Its average miss was {f['mae'][f['method']]} runs" + ("" if f["method"] == "last" else f", against {f['mae']['last']} for simply repeating last season")
    T["fc.n"] = f"{miss}, so treat it as a sensible guess. The range covers about 80% of past errors." + (f" {REPORTED[f['y']]}" if f["y"] in REPORTED and not live else "")

    C = extra["titles"]; most = max(C.values()); lead = sorted(k for k, c in C.items() if c == most); champ = [s for s in done if s["championName"]][-1]
    T["champs.h"] = f"{word(len(done)).capitalize()} seasons, {word(len(C))} different champions"
    T["champs.p"] = f"{names(lead)} {'have' if len(lead) > 1 else 'has'} {word(most)} titles{' each' if len(lead) > 1 else ''}. " + (
        "Bengaluru waited eighteen seasons for one, then won two in a row." if champ["y"] == 2026 else f"{champ['championName']} won in {champ['y']}, their {nth_word(C[extra['nameOf'][champ['champion']]])}.")

    M, ys = story["metrics"], sorted(int(y) for y in story["metrics"][1]["sim"]["bySeason"])
    good = max(M[i]["sim"]["ece"] for i in (0, 1)) < .02
    T["model.h"] = "When it says 70%, it happens about 70% of the time" if good else "How close the odds come to what happened"
    T["model.p"] = f"Before each ball, the model estimates how likely the batting side is to win. It was tested on {len(ys)} seasons, {ys[0]} to {ys[-1]}{' so far' if live and ys[-1] == last else ''}, and for each one it was trained only on the seasons before."
    T["model.n"] = (f"It picks the eventual winner on {100 * M[1]['sim']['acc']:.0f}% of chase balls and {100 * M[0]['sim']['acc']:.0f}% of first-innings balls. Accuracy flatters any model late in a chase, "
                    "when the answer is obvious, so the chart shows the harder test: whether the odds it quotes are the odds you get.")
    T["model.balls"] = (f"Only one match in the first nineteen seasons looks like needing 17 with the last pair in and 29 balls left. No model can learn that moment from results. "
                        f"But there are {story['totals']['balls'] // 5000 * 5000:,} examples of what a single ball does.")
    wins = [i for i in (0, 1) if min(M[i], key=lambda k: M[i][k]["logloss"]) == "sim"]; real = [i for i in (0, 1) if M[i]["sim"]["vsLogit"][2] < 0]
    T["margin.h"] = "It leads the alternatives, narrowly" if len(wins) == 2 else "It is level with simpler alternatives"
    T["margin.p"] = f"Against {M[1]['sim']['matches']:,} matches, the ball-by-ball model has the lowest log loss " + {2: "in both innings", 1: "in chases only" if wins == [1] else "in first innings only", 0: "in neither innings"}[len(wins)] + ". " + (
        "Its lead over logistic regression holds up when matches are resampled." if len(real) == 2 else "Its lead over logistic regression holds up when matches are resampled for chases, but for first innings it could be chance." if real == [1]
        else "The difference from plain logistic regression is small enough to be chance. The case for it is that it also gives sensible odds in rare situations.")
    fresh = [y for y in ys if y >= 2027]
    T["model.clean"] = ("The first ball-by-ball version won on 2021 to 2023, then lost on 2024 to 2026, when scoring rose past anything it had trained on. The 60-match rule was added after seeing that, so those seasons are no longer a clean test. "
                        + (f"Seasons from 2027 are. In {fresh[-1]}{' so far' if live and fresh[-1] == last else ''}, its chase log loss is {M[1]['sim']['bySeason'][fresh[-1]]:.3f}, against {M[1]['logit']['bySeason'][fresh[-1]]:.3f} for logistic regression." if fresh else "IPL 2027 will be."))
    return T


def render(T, folder):
    """Fill every data-t element. Unknown or unused keys are an error, so pages and text cannot drift apart."""
    used = set()
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".html"): continue
        p = os.path.join(folder, f)
        with open(p, encoding="utf-8") as fh: s = fh.read()
        def put(m): used.add(m[3]); return m[1] + html.escape(T[m[3]], quote=False) + m[4]
        new = re.sub(r'(<(\w+)[^>]*\sdata-t="([\w.]+)"[^>]*>).*?(</\2>)', put, s, flags=re.S)
        if new != s:
            with open(p, "w", encoding="utf-8", newline="\n") as fh: fh.write(new)
    if used != set(T): raise SystemExit(f"text without a place on a page: {set(T) - used}")
