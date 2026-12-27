"""Read the IPL and every other league into one table. See ../more-leagues.md"""
import collections, glob, json, os, pickle, sys, zipfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); S = os.path.join(HERE, "cache")
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import ballsim as B, load as L
LEADING = {"Afghanistan", "Australia", "Bangladesh", "England", "India", "Ireland", "New Zealand", "Pakistan", "South Africa", "Sri Lanka", "West Indies", "Zimbabwe"}


def read(comp, path, skip):
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if not n.endswith(".json"): continue
            m = json.loads(z.read(n)); i = m["info"]
            why = ("not men" if i["gender"] != "male" else "other format" if i.get("overs") != 20 or i.get("balls_per_over", 6) != 6 else "no team list" if "players" not in i
                   else "smaller nations" if comp == "t20i" and not set(i["teams"]) <= LEADING else "nothing bowled" if not any(o["deliveries"] for x in m["innings"] for o in x.get("overs", [])) else None)
            if why: skip[comp, why] += 1; continue
            yield n[:-5], m


def build():
    raw, skip = [], collections.Counter()
    for p in [os.path.join(ROOT, "data", "ipl_json.zip")] + sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.zip"))):
        comp = {"ipl_json": "ipl", "ssm_male": "ssm", "t20s_male": "t20i"}.get(os.path.basename(p)[:-4], os.path.basename(p)[:-4])
        raw += [(comp, i, m) for i, m in read(comp, p, skip)]
    raw.sort(key=lambda t: (t[2]["info"]["dates"][0], t[0], str(t[2]["info"].get("event", {}).get("match_number", 999)).zfill(4), t[1]))
    ms, R = [], collections.defaultdict(list)
    for comp, mid, m in raw:
        i, o = m["info"], m["info"]["outcome"]; reg = i["registry"]["people"]; inns = [x for x in m["innings"] if not x.get("super_over")]
        name = (lambda t: L.NAMES[L.FRANCHISE[t]] if t in L.FRANCHISE else t) if comp == "ipl" else (lambda t: t)
        first = inns[0]["team"]; second = [t for t in i["teams"] if t != first][0]; tg = inns[1].get("target", {}) if len(inns) > 1 else {}; ov = tg.get("overs", 20)
        rec = dict(id=mid, comp=comp, date=i["dates"][0], season=int(i["dates"][0][:4]), t1=f"{comp}|{name(first)}", t2=f"{comp}|{name(second)}", venue=i["venue"].split(",")[0].replace(".", ""), city=i.get("city") or i["venue"].split(",")[-1].strip(),
                   winner=o.get("winner") and f"{comp}|{name(o['winner'])}", result=o.get("result"), dls="method" in o, max_balls=int(ov) * 6 + round((ov % 1) * 10), target=tg.get("runs"), scores=[],
                   players={f"{comp}|{name(t)}": [reg[p] for p in i["players"][t]] for t in i["teams"]})
        for j, inn in enumerate(inns[:2]):
            if not inn.get("overs"): continue
            s = w = b = 0
            for over in inn["overs"]:
                for d in over["deliveries"]:
                    x = d.get("extras", {}); wd, nb = "wides" in x, "noballs" in x; k = [z for z in d.get("wickets", []) if z["kind"] not in L.NOT_A_DISMISSAL]
                    for c, v in zip(("m", "inn", "over", "bat", "bowl", "non", "tot", "wide", "nb", "wk", "s0", "w0", "b0"),
                                    (len(ms), j, over["over"], reg[d["batter"]], reg[d["bowler"]], reg[d["non_striker"]], d["runs"]["total"], wd, nb, len(k), s, w, b)): R[c].append(v)
                    s += d["runs"]["total"]; w += len(k); b += not (wd or nb)
            rec["scores"].append([s, w, b])
        if len(rec["scores"]) == 2 and not rec["target"] and not rec["dls"]: rec["target"] = rec["scores"][0][0] + 1      # some leagues leave it out
        ms.append(rec)
    D = {k: np.array(v) for k, v in R.items()}; D["season"] = np.array([m["season"] for m in ms])[D["m"]]
    env, seen, every = [], collections.defaultdict(list), []           # each league's own last 60 full first innings
    for m in ms:
        h = seen[m["comp"]]; env.append(np.mean(h[-60:]) if len(h) >= 10 else np.mean(every[-60:]) if every else 155.)
        if m["max_balls"] == 120 and not m["dls"] and m["result"] != "no result" and len(m["scores"]) == 2: h.append(m["scores"][0][0]); every.append(m["scores"][0][0])
    usable = np.array([m["result"] != "no result" and not m["dls"] and len(m["scores"]) == 2 and (m["target"] or 0) > 0 for m in ms])
    out = dict(D=D, ms=ms, env=np.array(env), maxb=np.array([m["max_balls"] for m in ms]), tgt=np.array([m["target"] or 0 for m in ms]), usable=usable, decided=usable & np.array([m["winner"] is not None for m in ms]),
               second=np.array([m["winner"] == m["t2"] for m in ms]), c=B.outcome(D))
    os.makedirs(S, exist_ok=True)
    with open(os.path.join(S, "d.pkl"), "wb") as f: pickle.dump(out, f)
    print("left out:", dict(skip)); return out


if __name__ == "__main__":
    d = build(); ms = d["ms"]; print(len(ms), "matches", len(d["c"]), "balls")
    for c in sorted({m["comp"] for m in ms}):
        k = [j for j, m in enumerate(ms) if m["comp"] == c]; q = d["decided"][k]
        print(f"{c:5} {len(k):5} matches, {q.sum():5} testable, {ms[k[0]]['date'][:4]}-{ms[k[-1]]['date'][:4]}, first innings {np.mean([ms[j]['scores'][0][0] for j in k if d['decided'][j] and ms[j]['max_balls'] == 120]):.0f}, chases won {d['second'][k][q].mean():.2f}")
