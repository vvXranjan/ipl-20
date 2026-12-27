"""Checks the site's data and every headline number against the raw Cricsheet files.

Deliberately shares no code with pipeline/. Needs only the standard library:
    python3 tests/run.py
"""
import hashlib, html, json, os, re, statistics as st, unittest, zipfile
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
site = lambda n: os.path.join(ROOT, "site", n)
js = lambda n: json.load(open(site("data/" + n), encoding="utf-8"))
text = lambda n: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", open(site(n), encoding="utf-8").read())))
with zipfile.ZipFile(os.path.join(ROOT, "data", "ipl_json.zip")) as z:
    RAW = {n[:-5]: json.loads(z.read(n)) for n in z.namelist() if n.endswith(".json")}
RAW = {k: m for k, m in RAW.items() if any(o["deliveries"] for i in m["innings"] for o in i.get("overs", []))}
STORY, IDX, META = js("story.json"), js("matches.json"), js("meta.json")
MATCH = [dict(zip(IDX["cols"], r)) for r in IDX["rows"]]
YEARS = sorted({int(m["info"]["dates"][0][:4]) for m in RAW.values()})
FINALS = {int(m["info"]["dates"][0][:4]): m for m in RAW.values() if m["info"].get("event", {}).get("stage") == "Final"}
LIVE = YEARS[-1] if YEARS[-1] not in FINALS else None
CHART = [s["y"] for s in STORY["seasons"]]; LAST = CHART[-1]           # seasons with enough matches to chart
NOW = f"{LAST} so far" if LAST == LIVE else str(LAST)


def deliveries(y=None):
    for m in RAW.values():
        if y and int(m["info"]["dates"][0][:4]) != y: continue
        for n, inn in enumerate(i for i in m["innings"] if not i.get("super_over")):
            for o in inn["overs"]:
                for b in o["deliveries"]: yield n, o["over"], b

legal = lambda b: not ({"wides", "noballs"} & set(b.get("extras", {})))
six = lambda b: b["runs"]["batter"] == 6 and not b["runs"].get("non_boundary")
def over_rate(y, o):
    r = n = 0
    for _, ov, b in deliveries(y):
        if ov == o: r += b["runs"]["total"]; n += legal(b)
    return round(6 * r / n, 1)
def full_first(y):
    out = []
    for m in RAW.values():
        i = m["info"]
        if int(i["dates"][0][:4]) != y or "method" in i["outcome"] or i["outcome"].get("result") == "no result": continue
        if len(m["innings"]) > 1 and m["innings"][1].get("target", {}).get("overs", 20) != 20: continue
        out.append(sum(b["runs"]["total"] for o in m["innings"][0]["overs"] for b in o["deliveries"]))
    return out


# SHA-256 of every frozen model. A frozen model never changes, so neither do these.
FROZEN = {2027: "d4e735ee7a3170c0e4e408bccf2af5ae7b0408e9318b0ec177f847cad801ba25"}
CHALLENGERS = {2027: "cb50e8b683d714f6ae6b9a59498a01c0c3b9c7d4b3588689a8408a0f91efd8f6"}


class Scorecard(unittest.TestCase):
    def test_frozen_models_are_untouched(self):
        folder = os.path.join(ROOT, "frozen"); self.assertEqual({f for f in os.listdir(folder) if f.endswith(".json")}, {f"{y}.json" for y in FROZEN} | {f"{y}-challenger.json" for y in CHALLENGERS})
        for y, name, sha in [(y, f"{y}.json", s) for y, s in FROZEN.items()] + [(y, f"{y}-challenger.json", s) for y, s in CHALLENGERS.items()]:
            with open(os.path.join(folder, name), "rb") as f: raw = f.read()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), sha); F = json.loads(raw)
            self.assertEqual(F["season"], y); self.assertLess(F["through"], str(y)); self.assertLess(F["frozen"], str(y))

    def test_every_eligible_match_is_graded(self):
        cards = js("scorecard.json"); self.assertEqual([c["y"] for c in cards], sorted(FROZEN, reverse=True))
        for c in cards:
            ms = {k: m for k, m in RAW.items() if m["info"]["dates"][0].startswith(str(c["y"]))}
            want = {k: m for k, m in ms.items() if m["info"]["outcome"].get("winner") and "method" not in m["info"]["outcome"] and sum(bool(i.get("overs")) for i in m["innings"][:2]) == 2}
            self.assertEqual((c["played"], c["graded"], c["id"]), (len(ms), len(want), FROZEN[c["y"]])); self.assertEqual({r[0] for r in c["rows"]}, set(want))
            self.assertEqual(c["done"], c["y"] in FINALS or c["y"] < YEARS[-1])
            for r in c["rows"]:
                self.assertEqual(META["teams"][r[4]], want[r[0]]["info"]["outcome"]["winner"]); self.assertTrue(0 < r[5] < 1)
                self.assertEqual(r[6], sum(len(o["deliveries"]) for i in want[r[0]]["innings"][:2] for o in i["overs"]))
            if want:                                                 # the headline is the average of the matches listed, ball by ball
                for k, j in [("sim", 7), ("logit", 8)] + [("rival", 9)] * (c["y"] in CHALLENGERS): self.assertAlmostEqual(sum(r[6] * r[j] for r in c["rows"]) / sum(r[6] for r in c["rows"]), c["score"][k]["all"], places=3)
            self.assertEqual("lead" in c, len(want) >= 10); self.assertEqual(c.get("rival", {}).get("id"), CHALLENGERS.get(c["y"]))
            if "rival" in c: self.assertEqual("lead" in c["rival"], len(want) >= 10)


class Data(unittest.TestCase):
    def test_every_match_present(self):
        self.assertEqual({m["id"] for m in MATCH}, set(RAW)); self.assertGreaterEqual(sum(m["date"] < "2027" for m in MATCH), 1240)

    def test_what_the_data_covers(self):
        self.assertEqual((META["seasons"], META["live"], META["matches"], META["through"]), (YEARS, LIVE, len(RAW), max(m["info"]["dates"][0] for m in RAW.values())))
        self.assertEqual(META["completed"], len(YEARS) - bool(LIVE)); self.assertIn(CHART, (YEARS, YEARS[:-1])); self.assertEqual("live" in STORY, bool(LIVE))

    def test_live_season(self):
        if not LIVE: self.skipTest("no season in progress")
        d, ms = STORY["live"], [m for m in RAW.values() if m["info"]["dates"][0].startswith(str(LIVE))]
        self.assertEqual(d["matches"], len(ms)); w = Counter()
        for m in ms:
            if not m["info"]["event"].get("stage"): w[m["info"]["outcome"].get("winner") or m["info"]["outcome"].get("eliminator")] += 1
        self.assertEqual({META["teams"][t[0]]: t[1] for t in d["table"] if t[1]}, {k: v for k, v in w.items() if k})
        r = Counter()
        for _, _, b in deliveries(LIVE): r[b["batter"]] += b["runs"]["batter"]
        self.assertEqual([x[2] for x in d["runs"]], [n for _, n in r.most_common(5)])

    def test_scores_match_raw(self):
        for m in MATCH:
            for (r, w, _), inn in zip(m["scores"], [i for i in RAW[m["id"]]["innings"] if not i.get("super_over")]):
                self.assertEqual(r, sum(b["runs"]["total"] for o in inn["overs"] for b in o["deliveries"]), m["id"])

    def test_winning_chases_reach_target(self):
        for m in MATCH:
            if "wicket" in m["res"] and "D/L" not in m["res"]: self.assertGreaterEqual(m["scores"][1][0], m["target"], m["id"])

    def test_ball_files(self):
        for y in YEARS:
            for mid, d in js(f"balls-{y}.json").items():
                m = next(z for z in MATCH if z["id"] == mid)
                for n, s in enumerate(m["scores"]): self.assertEqual(s[0], sum(b[5] for b in d["b"] if b[0] == n))
                self.assertTrue(all(b[9] is None or 0 <= b[9] <= 1000 for b in d["b"]))

    def test_binary_sizes(self):
        self.assertEqual(os.path.getsize(site("data/tapestry.bin")), len(RAW) * 240)
        self.assertEqual(os.path.getsize(site("data/chase.bin")), len(CHART) * 20 * 10 * 280)

    def test_chase_odds_are_sane(self):
        t = open(site("data/chase.bin"), "rb").read()
        at = lambda s, o, w, n: t[((s * 20 + o) * 10 + w) * 280 + n - 1]
        for s in (0, 9, len(CHART) - 1):
            for o in range(20):
                for w in range(10):
                    v = [at(s, o, w, n) for n in range(1, 281)]
                    self.assertTrue(all(a >= b for a, b in zip(v, v[1:])), "needing more runs never helps")
                    if w: self.assertTrue(all(at(s, o, w, n) <= at(s, o, w - 1, n) + 1 for n in range(2, 281)), "losing a wicket never helps")


class Teams(unittest.TestCase):
    """teams.json and the records the team pages derive from matches.json."""
    NAMES = {"CSK": {"Chennai Super Kings"}, "MI": {"Mumbai Indians"}, "DC": {"Delhi Daredevils", "Delhi Capitals"},
             "PBKS": {"Kings XI Punjab", "Punjab Kings"}, "RCB": {"Royal Challengers Bangalore", "Royal Challengers Bengaluru"},
             "RPS": {"Rising Pune Supergiant", "Rising Pune Supergiants"}, "SRH": {"Sunrisers Hyderabad"}, "DCH": {"Deccan Chargers"}}

    def test_every_franchise_has_data(self):
        self.assertEqual(set(js("teams.json")), {m["t1"] for m in MATCH} | {m["t2"] for m in MATCH}); self.assertEqual(set(js("teams.json")), set(META["teams"]))

    def test_win_loss(self):
        for t, names in self.NAMES.items():
            r = Counter()
            for m in RAW.values():
                if names & set(m["info"]["teams"]):
                    o = m["info"]["outcome"]; w = o.get("winner") or o.get("eliminator")
                    r["n" if not w else "w" if w in names else "l"] += 1
            ms = [m for m in MATCH if t in (m["t1"], m["t2"])]
            self.assertEqual((r["w"], r["l"], r["n"]), (sum(m["won"] == t for m in ms), sum(bool(m["won"]) and m["won"] != t for m in ms), sum(not m["won"] for m in ms)), t)

    def test_top_players_and_rivalries(self):
        T = js("teams.json")
        for t, names in self.NAMES.items():
            runs, wk, vs = Counter(), Counter(), defaultdict(Counter)
            for m in RAW.values():
                if not names & set(m["info"]["teams"]): continue
                pid = m["info"]["registry"]["people"]; foe = next(x for x in m["info"]["teams"] if x not in names)
                for inn in m["innings"]:
                    if inn.get("super_over"): continue
                    for o in inn["overs"]:
                        for b in o["deliveries"]:
                            if inn["team"] in names: runs[pid[b["batter"]]] += b["runs"]["batter"]; vs[foe][pid[b["batter"]]] += b["runs"]["batter"]
                            else: wk[pid[b["bowler"]]] += sum(w["kind"] not in ("run out", "retired hurt", "retired out", "obstructing the field") for w in b.get("wickets", [])[:1])
            self.assertEqual([r[3] for r in T[t]["bat"][:8]], [n for _, n in runs.most_common(8)], t)
            self.assertEqual([r[3] for r in T[t]["bowl"][:8]], [n for _, n in wk.most_common(8)], t)
            if t != "MI" and t != "CSK": continue
            other = {"MI": ("CSK", "Chennai Super Kings"), "CSK": ("MI", "Mumbai Indians")}[t]
            self.assertEqual(T[t]["vs"][other[0]]["bat"][2], vs[other[1]].most_common(1)[0][1])


class Claims(unittest.TestCase):
    """Each sentence on the page that carries a number, recomputed from raw files."""
    page = text("index.html")
    def says(self, s): self.assertIn(s, self.page)

    def test_overs(self):
        v, base = over_rate(LAST, 1), [over_rate(2008, o) for o in range(20)]; self.says(f"{v:.1f} runs")
        if "only at the death" in self.page: self.assertTrue(all(x < v for x in base[:15])); self.assertTrue(any(x >= v for x in base[15:]))

    def test_totals(self):
        m = st.median(full_first(LAST)); self.says(f"in {NOW} reached {m:g} or more")
        self.assertEqual("Now it is the median" in self.page, 195 <= m <= 208)
        self.assertEqual(sum(s[0] >= 200 for m in MATCH if m["date"][:4] == "2009" for s in m["scores"]), 1)
        for lo, hi in ((2008, 2022), (2023, 9999)):
            r = [m["res"].startswith("by") and "run" in m["res"] for m in MATCH if lo <= int(m["date"][:4]) <= hi and 180 <= m["scores"][0][0] < 200
                 and m["maxBalls"] == 120 and "D/L" not in m["res"] and m["res"].startswith("by")]
            self.says(f"{sum(r)} times in {len(r)}")

    def test_batters(self):
        got = {}
        for y in (2008, LAST):
            runs = balls = faced = sixes = 0
            for m in (m for m in RAW.values() if int(m["info"]["dates"][0][:4]) == y):
                for inn in m["innings"]:
                    if inn.get("super_over"): continue
                    c = Counter()
                    for o in inn["overs"]:
                        for b in o["deliveries"]:
                            sixes += six(b)
                            if "wides" in b.get("extras", {}): continue
                            faced += 1; c[b["batter"]] += 1
                            if c[b["batter"]] <= 5: runs += b["runs"]["batter"]; balls += 1
            n = sum(m["date"][:4] == str(y) for m in MATCH)
            got[y] = f"{100 * runs / balls:.0f}", f"{faced / sixes:.1f}", f"{sixes / n:.1f}"
        a, z = got[2008], got[LAST]
        for s in (f"in {NOW} strikes at {z[0]}", f"that was {a[0]}", a[1], z[1], f"{a[2]} a match in 2008, {z[2]} in {NOW}"): self.says(s)

    def test_leading_scorer(self):
        r = Counter()
        for m in RAW.values():
            pid = m["info"]["registry"]["people"]
            for inn in m["innings"]:
                if inn.get("super_over"): continue
                for o in inn["overs"]:
                    for b in o["deliveries"]: r[pid[b["batter"]]] += b["runs"]["batter"]
        (_, x), (_, y) = r.most_common(2); self.says(f"has {x:,} IPL runs, {x - y:,} more than anyone else")
        self.assertEqual(STORY["volume"][0]["of"], sum(v >= 1000 for v in r.values()))

    def test_toss(self):
        w = defaultdict(list)
        for m in RAW.values():
            i = m["info"]
            if "winner" in i["outcome"] and "method" not in i["outcome"]: w[i["toss"]["decision"]].append(i["toss"]["winner"] == i["outcome"]["winner"])
        p = lambda x: f"{100 * sum(x) / len(x):.1f}%"
        for v in (p(w["field"] + w["bat"]), p(w["field"]), p(w["bat"])): self.says(v)

    def test_titles(self):
        c = Counter(m["won"] for m in MATCH if m["stage"] == "Final" and m["won"]); top = max(c.values())
        for t, n in c.items(): self.assertEqual(META["teams"][t] in self.page.split("different champions")[1].split(" title")[0], n == top, t)
        self.says({8: "eight", 9: "nine", 10: "ten"}.get(len(c), "") + " different champions")

    def test_forecast(self):
        f = STORY["forecast"]; self.assertEqual(f["y"], max(y for y in YEARS if y != LIVE) + 1); self.says(f"{f['lo']} to {f['hi']}"); self.says(f"average miss was {f['mae'][f['method']]} runs")
        self.assertLessEqual(f["mae"][f["method"]], min(f["mae"].values())); self.assertIn(str(f["mid"]), self.page.split("The forecast range")[0][-60:])

    def test_model_page(self):
        t, m = text("model.html"), STORY["metrics"]
        self.assertIn(f"{100 * m['1']['sim']['acc']:.0f}% of chase balls and {100 * m['0']['sim']['acc']:.0f}% of first-innings", t)
        for i in "01":
            self.assertLess(m[i]["sim"]["ece"], .03)       # beyond this the odds should not be published
        best = all(min(m[i], key=lambda k: m[i][k]["logloss"]) == "sim" for i in "01")
        self.assertEqual("It leads the alternatives" in t, best); self.assertEqual("lowest log loss in both innings" in t, best)


if __name__ == "__main__":
    from report import Result
    unittest.main(testRunner=unittest.TextTestRunner(resultclass=Result), warnings="ignore")
