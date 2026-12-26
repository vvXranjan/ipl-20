"""Checks the site's data and every headline number against the raw Cricsheet files.

Deliberately shares no code with pipeline/. Needs only the standard library:
    python3 tests/run.py
"""
import json, os, re, statistics as st, unittest, zipfile
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
site = lambda n: os.path.join(ROOT, "site", n)
js = lambda n: json.load(open(site("data/" + n), encoding="utf-8"))
text = lambda n: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", open(site(n), encoding="utf-8").read()))
with zipfile.ZipFile(os.path.join(ROOT, "data", "ipl_json.zip")) as z:
    RAW = {n[:-5]: json.loads(z.read(n)) for n in z.namelist() if n.endswith(".json")}
STORY, IDX = js("story.json"), js("matches.json")
MATCH = [dict(zip(IDX["cols"], r)) for r in IDX["rows"]]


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


class Data(unittest.TestCase):
    def test_every_match_present(self):
        self.assertEqual({m["id"] for m in MATCH}, set(RAW)); self.assertEqual(len(MATCH), 1243)

    def test_scores_match_raw(self):
        for m in MATCH:
            for (r, w, _), inn in zip(m["scores"], [i for i in RAW[m["id"]]["innings"] if not i.get("super_over")]):
                self.assertEqual(r, sum(b["runs"]["total"] for o in inn["overs"] for b in o["deliveries"]), m["id"])

    def test_winning_chases_reach_target(self):
        for m in MATCH:
            if "wicket" in m["res"] and "D/L" not in m["res"]: self.assertGreaterEqual(m["scores"][1][0], m["target"], m["id"])

    def test_ball_files(self):
        for y in range(2008, 2027):
            for mid, d in js(f"balls-{y}.json").items():
                m = next(z for z in MATCH if z["id"] == mid)
                for n, s in enumerate(m["scores"]): self.assertEqual(s[0], sum(b[5] for b in d["b"] if b[0] == n))
                self.assertTrue(all(b[9] is None or 0 <= b[9] <= 1000 for b in d["b"]))

    def test_binary_sizes(self):
        self.assertEqual(os.path.getsize(site("data/tapestry.bin")), 1243 * 240)
        self.assertEqual(os.path.getsize(site("data/chase.bin")), 19 * 20 * 10 * 280)

    def test_chase_odds_are_sane(self):
        t = open(site("data/chase.bin"), "rb").read()
        at = lambda s, o, w, n: t[((s * 20 + o) * 10 + w) * 280 + n - 1]
        for s in (0, 9, 18):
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
        self.assertEqual(set(js("teams.json")), {m["t1"] for m in MATCH} | {m["t2"] for m in MATCH})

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
        self.assertEqual((over_rate(2026, 1), over_rate(2008, 16)), (9.8, 9.8)); self.says("reached 9.8 runs an over only at the death")
        self.assertTrue(all(over_rate(2008, o) < 9.8 for o in range(16)))

    def test_totals(self):
        self.assertEqual(st.median(full_first(2026)), 201); self.says("reached 201 or more")
        self.assertEqual(sum(s[0] >= 200 for m in MATCH if m["date"][:4] == "2009" for s in m["scores"]), 1)
        for lo, hi, claim in ((2008, 2022, "104 times in 164"), (2023, 2026, "27 times in 54")):
            r = [m["res"].startswith("by") and "run" in m["res"] for m in MATCH if lo <= int(m["date"][:4]) <= hi and 180 <= m["scores"][0][0] < 200
                 and m["maxBalls"] == 120 and "D/L" not in m["res"] and m["res"].startswith("by")]
            self.assertEqual(f"{sum(r)} times in {len(r)}", claim); self.says(claim)

    def test_batters(self):
        for y, sr, bps, per in ((2008, 97, 21.0, 10.7), (2026, 129, 11.7, 19.3)):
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
            self.assertEqual((round(100 * runs / balls), round(faced / sixes, 1), round(sixes / n, 1)), (sr, bps, per))
        for s in ("strikes at 129", "that was 97", "21.0", "11.7", "10.7 a match in 2008, 19.3 in 2026"): self.says(s)

    def test_kohli(self):
        r = Counter()
        for _, _, b in deliveries(): r[b["batter"]] += b["runs"]["batter"]
        (a, x), (_, y) = r.most_common(2)
        self.assertEqual((a, x), ("V Kohli", 9336)); self.assertGreaterEqual(x - y, 2000)
        k = STORY["volume"][0]; self.assertEqual((k["n"], k["rank"], k["of"]), ("V Kohli", 19, 112)); self.says("19th of 112")

    def test_toss(self):
        w = defaultdict(list)
        for m in RAW.values():
            i = m["info"]
            if "winner" in i["outcome"] and "method" not in i["outcome"]: w[i["toss"]["decision"]].append(i["toss"]["winner"] == i["outcome"]["winner"])
        p = lambda x: f"{100 * sum(x) / len(x):.1f}%"
        for v in (p(w["field"] + w["bat"]), p(w["field"]), p(w["bat"])): self.says(v)

    def test_titles(self):
        c = Counter(m["won"] for m in MATCH if m["stage"] == "Final")
        self.assertEqual((sum(c.values()), c["CSK"], c["MI"], c["RCB"]), (19, 5, 5, 2))

    def test_forecast(self):
        f = STORY["forecast"]; self.says(f"near {f['mid']}"); self.says(f"{f['lo']} to {f['hi']}"); self.says(f"{f['mae'][f['method']]} runs, against {f['mae']['last']}")

    def test_model_page(self):
        t, m = text("model.html"), STORY["metrics"]
        self.assertIn(f"{100 * m['1']['sim']['acc']:.0f}% of chase balls and {100 * m['0']['sim']['acc']:.0f}% of first-innings", t)
        for i in "01":
            self.assertLess(m[i]["sim"]["ece"], .015)
            self.assertEqual(min(m[i], key=lambda k: m[i][k]["logloss"]), "sim")


if __name__ == "__main__":
    unittest.main(warnings="ignore")
