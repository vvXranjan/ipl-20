"""Turn the cached deliveries and win probabilities into the files the site reads."""
import hashlib, json, os, pickle
from collections import defaultdict
import numpy as np
import load as L, model as M, copy_text, scorecard

C = pickle.load(open(os.path.join(L.ROOT, "data", "cache.pkl"), "rb"))
matches, D, names, wp, env = C["matches"], C["D"], C["names"], C["wp"], C["env"]
OUT = os.path.join(L.ROOT, "site", "data")
F, TEAM_NAMES = C["teams"]
SE, mm = D["season"], D["m"]
SEASONS = [int(y) for y in np.unique(SE)]
# A season is over once its final is played, or once a later season has begun.
final_of = {m["season"]: m for m in matches if m["stage"] == "Final"}
DONE = [y for y in SEASONS if y in final_of or y < SEASONS[-1]]
LIVE = SEASONS[-1] if SEASONS[-1] not in DONE else None
MIN_MATCHES = 20      # a season joins the season-by-season charts after this many full first innings
legal, faced = ~D["wide"] & ~D["nb"], ~D["wide"]
six, four = (D["r"] == 6) & D["boundary"], (D["r"] == 4) & D["boundary"]
start = np.searchsorted(mm, np.arange(len(matches) + 1))


def dump(name, obj):
    p = os.path.join(OUT, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, separators=(",", ":"), allow_nan=False)
    print(f"{name:16} {os.path.getsize(p) / 1024:8.0f} KB")


# ---------- win probability chain: value before and after every ball ----------
after = np.full(len(mm), np.nan)
for i, m in enumerate(matches):
    a, b = start[i], start[i + 1]
    if not C["usable"][i]:
        continue
    w, inn = wp[a:b], D["inn"][a:b]
    nxt = np.append(w[1:], np.nan)
    turn = np.where(inn[:-1] != inn[1:])[0]
    nxt[turn] = 1 - nxt[turn]
    champ = m["winner"]
    nxt[-1] = 0.5 if champ is None else float(champ == (m["t2"] if inn[-1] else m["t1"]))
    after[a:b] = nxt
delta = np.nan_to_num(after - wp)

# ---------- expected runs and wickets for that season and over ----------
exp_bat, exp_con, exp_wk = (np.zeros(len(mm)) for _ in range(3))
conceded = D["tot"] - D["byes"]
for y in SEASONS:
    for o in range(20):
        q = (SE == y) & (D["over"] == o)
        exp_bat[q & faced] = D["r"][q & faced].mean()
        exp_con[q] = conceded[q].mean()
        exp_wk[q] = D["bw"][q].mean()

# ---------- tapestry: 1 byte per legal ball, 240 per match ----------
tap = np.zeros((len(matches), 240), np.uint8)
code = np.select([D["wk"] > 0, six, four, D["tot"] >= 2, D["tot"] == 1], [6, 5, 4, 3, 2], 1)
pos = np.minimum(np.where(legal, D["b1"] - 1, D["b1"]), 119) + D["inn"] * 120
np.maximum.at(tap, (mm, pos), code.astype(np.uint8))
tap.tofile(os.path.join(OUT, "tapestry.bin"))

# ---------- matches ----------
idx = []
for i, m in enumerate(matches):
    a, b = start[i], start[i + 1]
    p = np.where(D["inn"][a:b] == 0, wp[a:b], 1 - wp[a:b])
    won = m["winner"] or m["eliminator"]
    swing = low = None
    if C["usable"][i]:
        swing = round(float(np.abs(np.diff(p)).sum()), 2)
        low = round(float((p if won == m["t1"] else 1 - p).min()), 4) if won else None
    if m["result"] == "no result": res = "No result"
    elif m["eliminator"]: res = "Tied, won in the super over"
    elif "runs" in m["by"]: res = f"by {m['by']['runs']} run{'s' * (m['by']['runs'] != 1)}"
    else: res = f"by {m['by'].get('wickets')} wicket{'s' * (m['by'].get('wickets') != 1)}"
    idx.append([m["id"], m["date"], F[m["t1"]], F[m["t2"]], m["scores"], F.get(won), res + (" (D/L)" if m["dls"] else ""),
                m["stage"], m["venue"], m["city"], m["pom"], swing, low, m["max_balls"], m["target"], F[m["toss"]], m["toss_dec"]])
dump("matches.json", dict(cols=["id", "date", "t1", "t2", "scores", "won", "res", "stage", "venue", "city", "pom",
                                "swing", "low", "maxBalls", "target", "toss", "tossDec"], rows=idx))
for y in SEASONS:
    shard = {}
    for i, m in enumerate(matches):
        if m["season"] != y: continue
        a, b = start[i], start[i + 1]
        ppl = {}
        ref = lambda pid: ppl.setdefault(pid, len(ppl)) if pid else -1
        p = np.where(D["inn"][a:b] == 0, wp[a:b], 1 - wp[a:b])
        balls = [[int(D["inn"][j]), int(D["over"][j]), ref(D["bat"][j]), ref(D["bowl"][j]), int(D["r"][j]), int(D["tot"][j]),
                  1 if D["wide"][j] else 2 if D["nb"][j] else 0, str(D["kind"][j]) or 0, ref(D["out"][j]),
                  None if np.isnan(p[j - a]) else round(float(p[j - a]) * 1000)] for j in range(a, b)]
        shard[m["id"]] = dict(p=[[k, names[k]] for k in ppl], b=balls)
    dump(f"balls-{y}.json", shard)

# ---------- players ----------
bowler_ball = D["byes"] == 0
P = defaultdict(lambda: dict(bat={}, bowl={}, teams=[]))
team_bat = np.array([[F[m["t1"]], F[m["t2"]]] for m in matches])[mm, D["inn"]]
team_bowl = np.array([[F[m["t2"]], F[m["t1"]]] for m in matches])[mm, D["inn"]]
runout = D["kind"] == "run out"


def groups(key):
    order = np.argsort(key, kind="stable"); k = key[order]
    cut = np.append(np.where(np.append(True, k[1:] != k[:-1]))[0], len(k))
    return {str(k[cut[i]]): np.sort(order[cut[i]:cut[i + 1]]) for i in range(len(cut) - 1)}


g_out = groups(D["out"])
for pid, q in groups(D["bat"]).items():
    for y in np.unique(SE[q]):
        z = q[SE[q] == y]; f = z[faced[z]]
        outs = g_out.get(pid, np.array([], int)); outs = outs[SE[outs] == y]
        P[pid]["bat"][int(y)] = [len(np.unique(mm[z])), int(D["r"][z].sum()), len(f), len(outs), int(four[z].sum()), int(six[z].sum()),
                                 round(float((D["r"][f] - exp_bat[f]).sum()), 1), round(float(delta[f][~runout[f]].sum()), 3)]
    f = q[faced[q]]
    P[pid]["batO"] = [[int((D["over"][f] == o).sum()), int(D["r"][f][D["over"][f] == o].sum())] for o in range(20)]
    P[pid]["teams"] += [(int(SE[j]), str(team_bat[j])) for j in q[np.unique(mm[q], return_index=True)[1]]]
for pid, q in groups(D["bowl"]).items():
    for y in np.unique(SE[q]):
        z = q[SE[q] == y]
        ok = bowler_ball[z] & ~runout[z]
        P[pid]["bowl"][int(y)] = [len(np.unique(mm[z])), int(legal[z].sum()), int(conceded[z].sum()), int(D["bw"][z].sum()),
                                  int((legal[z] & (D["tot"][z] == 0)).sum()), round(float((exp_con[z] - conceded[z]).sum()), 1),
                                  round(float((D["bw"][z] - exp_wk[z]).sum()), 1), round(float(-delta[z][ok].sum()), 3)]
    P[pid]["bowlO"] = [[int((legal[q] & (D["over"][q] == o)).sum()), int(conceded[q][D["over"][q] == o].sum()), int(D["bw"][q][D["over"][q] == o].sum())] for o in range(20)]
    P[pid]["teams"] += [(int(SE[j]), str(team_bowl[j])) for j in q[np.unique(mm[q], return_index=True)[1]]]

mats = defaultdict(set)
for arr in ("bat", "bowl"):
    pairs = np.unique(np.char.add(np.char.add(D[arr].astype(str), "|"), mm.astype(str)))
    for s in pairs:
        a, b = s.split("|"); mats[a].add(b)
order = sorted(P, key=lambda k: -(sum(v[1] for v in P[k]["bat"].values()) + 22 * sum(v[3] for v in P[k]["bowl"].values())))
num = {k: i for i, k in enumerate(order)}

# "Plays like": nearest neighbours on a standardised style vector.
phases = [(0, 6), (6, 15), (15, 20)]
def style(pid):
    v = P[pid]; b, w = np.array(v.get("batO", np.zeros((20, 2)))), np.array(v.get("bowlO", np.zeros((20, 3))))
    s = np.array(list(v["bat"].values()) or [[0] * 8]).sum(0); t = np.array(list(v["bowl"].values()) or [[0] * 8]).sum(0)
    if s[2] >= 500 and (s[1] >= 22 * t[3] or t[1] < 500):
        n = b[:, 0].sum()
        return "bat", [b[a:z, 0].sum() / n for a, z in phases] + [100 * (b[a:z, 1].sum() + 6) / (b[a:z, 0].sum() + 4.6) / 100 for a, z in phases] + \
            [s[4] / s[2] * 5, s[5] / s[2] * 8, s[2] / max(s[0], 1) / 20]
    if t[1] >= 500:
        n = w[:, 0].sum()
        return "bowl", [w[a:z, 0].sum() / n for a, z in phases] + [(w[a:z, 1].sum() + 40) / (w[a:z, 0].sum() + 30) for a, z in phases] + \
            [t[4] / t[1] * 2, t[3] / t[1] * 10]
    return None, None
like = {}
for kind in ("bat", "bowl"):
    ks = [k for k in order if style(k)[0] == kind]
    X = np.array([style(k)[1] for k in ks], float); X = (X - X.mean(0)) / X.std(0)
    d = ((X[:, None] - X[None]) ** 2).sum(-1); np.fill_diagonal(d, 9e9)
    for i, k in enumerate(ks): like[k] = [num[ks[j]] for j in np.argsort(d[i])[:4]]
players = []
for k in order:
    v = P[k]; tm = []
    for y, t in sorted(v["teams"]):
        if t not in tm: tm.append(t)
    most = max(tm, key=[t for _, t in v["teams"]].count)              # the team they played most innings for
    players.append(dict(id=k, n=names[k], t=tm, c=most, m=len(mats[k]), bat=v["bat"], bowl=v["bowl"],
                        bo=v.get("batO"), wo=v.get("bowlO"), like=like.get(k, []), lk=style(k)[0]))
dump("players.json", players)

pair = groups(np.char.add(np.char.add(D["bat"].astype(str), "|"), D["bowl"].astype(str)))
mu = []
for k, q in pair.items():
    f = q[faced[q]]
    if len(f) >= 12:
        a, b = k.split("|")
        mu.append([num[a], num[b], len(f), int(D["r"][f].sum()), int((D["bw"][q] & (D["out"][q] == a)).sum()), int(six[f].sum())])
dump("matchups.json", mu)

# ---------- teams: what each player did for each franchise, and in each rivalry ----------
def bat_line(q):
    f = q[faced[q]]
    return [len(np.unique(mm[q])), int(D["r"][q].sum()), len(f), int(six[q].sum()),
            round(float((D["r"][f] - exp_bat[f]).sum()), 1), round(float(delta[f][~runout[f]].sum()), 2)]
def bowl_line(q):
    ok = bowler_ball[q] & ~runout[q]
    return [len(np.unique(mm[q])), int(D["bw"][q].sum()), int(legal[q].sum()), int(conceded[q].sum()),
            round(float((exp_con[q] - conceded[q]).sum()), 1), round(float(-delta[q][ok].sum()), 2)]
def best(who, q, line, cols, n):
    rows = {k: line(q[z]) for k, z in groups(D[who][q]).items()}
    keep = {k for c in cols for k in sorted(rows, key=lambda k: (-rows[k][c], k))[:n]}
    return [[k, names[k]] + rows[k] for k in sorted(keep, key=lambda k: (-rows[k][1], k))]
first = lambda rows: rows[0][1:4] if rows else None    # a washout can end before one side bats
teams = {}
for t in sorted(set(team_bat) | set(team_bowl)):
    b, w = np.where(team_bat == t)[0], np.where(team_bowl == t)[0]
    teams[t] = dict(bat=best("bat", b, bat_line, (1, 4, 5), 8), bowl=best("bowl", w, bowl_line, (1, 4, 5), 8),
                    vs={str(o): dict(bat=first(best("bat", b[team_bowl[b] == o], bat_line, (1,), 1)), bowl=first(best("bowl", w[team_bat[w] == o], bowl_line, (1,), 1)))
                        for o in sorted(set(team_bowl[b]) | set(team_bat[w]))})
dump("teams.json", teams)

# ---------- story ----------
seasons = []
nth = np.zeros(len(mm), int); cnt = defaultdict(int)
for j in np.where(faced)[0]:
    k = (mm[j], D["inn"][j], D["bat"][j]); cnt[k] += 1; nth[j] = cnt[k]
sr5 = {}
for y in SEASONS:
    q = SE == y; ms = [m for m in matches if m["season"] == y]
    full = [m["scores"][0][0] for m in ms if m["max_balls"] == 120 and not m["dls"] and m["result"] != "no result"]
    dec = [m for m in ms if m["winner"] and not m["dls"]]
    inns = [s for m in ms for s in m["scores"]]
    if y == LIVE and len(full) < MIN_MATCHES: continue
    fin = final_of.get(y); champ = fin and (fin["winner"] or fin["eliminator"]); ru = champ and (fin["t2"] if champ == fin["t1"] else fin["t1"])
    sr5[y] = float(100 * D["r"][q & faced & (nth <= 5)].mean())
    best_b = max(((sum(1 for _ in [0]), P[k]["bat"][y][1], k) for k in P if y in P[k]["bat"]), key=lambda t: t[1])
    best_w = max(((P[k]["bowl"][y][3], -P[k]["bowl"][y][2], k) for k in P if y in P[k]["bowl"]))
    seasons.append(dict(
        y=y, done=y in DONE, matches=len(ms), rpo=round(float(D["tot"][q].sum() / legal[q].sum() * 6), 2), first=round(float(np.mean(full)), 1),
        median=float(np.median(full)), p200=round(100 * np.mean([s[0] >= 200 for s in inns]), 1), n200=int(sum(s[0] >= 200 for s in inns)),
        sixes=int(six[q].sum()), fours=int(four[q].sum()), bps=round(float((q & faced).sum() / six[q].sum()), 1),
        dot=round(float(100 * (D["tot"][q & legal] == 0).mean()), 1),
        chase=round(100 * np.mean([m["winner"] == m["t2"] for m in dec]), 1),
        field=round(100 * np.mean([m["toss_dec"] == "field" for m in ms]), 1),
        overs=[round(float(D["tot"][q & (D["over"] == o)].sum() / legal[q & (D["over"] == o)].sum() * 6), 2) for o in range(20)],
        settle=[round(float(100 * D["r"][q & faced & (nth > a) & (nth <= a + 5)].mean()), 1) for a in range(0, 40, 5)],
        champion=F.get(champ), runnerup=F.get(ru), final=(fin or ms[-1])["id"], championName=champ,
        cap=[names[best_b[2]], best_b[1]], wkts=[names[best_w[2]], best_w[0]]))

y0 = np.array([s["first"] for s in seasons if s["done"]])      # forecast from finished seasons only
def fc(h):
    t = np.arange(5); b, a = np.polyfit(t, h[-5:], 1)
    return dict(last=h[-1], trend=a + b * 5, half=h[-1] + b / 2)
back = {k: [] for k in ("last", "trend", "half")}
for n in range(5, len(y0)):
    for k, v in fc(y0[:n]).items(): back[k].append(float(y0[n] - v))
mae = {k: round(float(np.mean(np.abs(v))), 1) for k, v in back.items()}
pick = min(mae, key=mae.get); mid = float(fc(y0)[pick]); rmse = float(np.sqrt(np.mean(np.square(back[pick]))))
forecast = dict(y=DONE[-1] + 1, number=len(DONE) + 1, method=pick, mid=round(mid), lo=round(mid - 1.28 * rmse), hi=round(mid + 1.28 * rmse), mae=mae, n=len(back[pick]),
                all={k: round(float(v), 1) for k, v in fc(y0).items()})

dec = [m for m in matches if m["winner"] and not m["dls"]]
def rate(xs):
    n, k = len(xs), int(sum(xs)); p = k / n; z = 1.96; c = (p + z * z / 2 / n) / (1 + z * z / n); h = z * np.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return dict(k=k, n=n, p=round(100 * p, 1), lo=round(float(100 * (c - h)), 1), hi=round(float(100 * (c + h)), 1))
toss = dict(all=rate([m["toss"] == m["winner"] for m in dec]),
            field=rate([m["toss"] == m["winner"] for m in dec if m["toss_dec"] == "field"]),
            bat=rate([m["toss"] == m["winner"] for m in dec if m["toss_dec"] == "bat"]),
            fieldRecent=rate([m["toss"] == m["winner"] for m in dec if m["toss_dec"] == "field" and m["season"] >= 2016]))

def board(side, col, floor):
    rows = []
    for k in P:
        v = np.array(list(P[k][side].values()) or [[0] * 8], float).sum(0)
        if v[2 if side == "bat" else 1] >= floor: rows.append((num[k], names[k], [round(float(x), 1) for x in v]))
    return [dict(p=r[0], n=r[1], v=r[2]) for r in sorted(rows, key=lambda r: -r[2][col])[:10]]
story = dict(seasons=seasons, forecast=forecast, toss=toss, metrics=C["metrics"],
             totals=dict(matches=len(matches), balls=len(mm), legal=int(legal.sum()), runs=int(D["tot"].sum()), sixes=int(six.sum()),
                         wickets=int(D["wk"].sum()), players=len(P), through=matches[-1]["date"]),
             boards=dict(runs=board("bat", 1, 500), true=board("bat", 6, 500), batWpa=board("bat", 7, 500),
                         wkts=board("bowl", 3, 500), saved=board("bowl", 5, 500), bowlWpa=board("bowl", 7, 500)),
             comebacks=[r[0] for r in sorted([r for r in idx if r[12] is not None and "super" not in r[6]], key=lambda r: r[12])[:6]],
             swings=[r[0] for r in sorted([r for r in idx if r[11] is not None], key=lambda r: -r[11])[:6]])

line = {}
for mid_ in story["comebacks"]:
    i = next(i for i, m in enumerate(matches) if m["id"] == mid_); a, b = start[i], start[i + 1]
    p = np.where(D["inn"][a:b] == 0, wp[a:b], 1 - wp[a:b]); p = p if matches[i]["winner"] == matches[i]["t1"] else 1 - p
    line[mid_] = [round(float(x) * 100, 1) for x in p] + [100]
story["comebackLines"] = line
big = [k for k in P if sum(v[1] for v in P[k]["bat"].values()) >= 1000]
tr = {k: sum(v[6] for v in P[k]["bat"].values()) for k in big}
story["volume"] = [dict(n=names[k], runs=int(sum(v[1] for v in P[k]["bat"].values())), true=round(tr[k]), rank=1 + sum(x > tr[k] for x in tr.values()), of=len(big))
                   for k in order if k in tr][:12]
def defend(lo, hi):
    xs = [m["winner"] == m["t1"] for m in dec if lo <= m["season"] <= hi and m["max_balls"] == 120 and 180 <= m["scores"][0][0] < 200]
    return rate(xs)
story["defend180"] = dict(early=defend(2008, 2022), late=defend(2023, 9999))
if LIVE:
    ms = [m for m in matches if m["season"] == LIVE]; tab = defaultdict(lambda: [0, 0, 0])
    for m in ms:
        won = m["winner"] or m["eliminator"]
        for t in (m["t1"], m["t2"]):
            if not m["stage"]: tab[F[t]][2 if won is None else 0 if won == t else 1] += 1
    lead = lambda side, col: [[k, names[k], P[k][side][LIVE][col]] for k in sorted((k for k in P if LIVE in P[k][side]), key=lambda k: (-P[k][side][LIVE][col], k))[:5]]
    story["live"] = dict(y=LIVE, number=len(DONE) + 1, matches=len(ms), latest=[m["id"] for m in ms[-6:]][::-1],
                         table=[[t] + v + [2 * v[0] + v[2]] for t, v in sorted(tab.items(), key=lambda kv: (-(2 * kv[1][0] + kv[1][2]), -kv[1][0], kv[0]))],
                         runs=lead("bat", 1), wkts=lead("bowl", 3))
with open(L.ARCHIVE, "rb") as f: source = hashlib.sha256(f.read()).hexdigest()
latest_full = [y for y in DONE if y == DONE[-1]] + ([LIVE] if LIVE else [])
active = sorted({F[t] for m in matches if m["season"] in latest_full for t in (m["t1"], m["t2"])})
meta = dict(seasons=SEASONS, completed=len(DONE), live=LIVE, through=matches[-1]["date"], matches=len(matches), source=source,
            teams={t: TEAM_NAMES[t] for t in teams}, active=active)
dump("meta.json", meta)
titles = defaultdict(int)
for y in DONE:
    c = final_of.get(y) and (final_of[y]["winner"] or final_of[y]["eliminator"])
    if c: titles[TEAM_NAMES[F[c]]] += 1
copy_text.render(copy_text.write(story, meta, dict(sr5=sr5, titles=titles, nameOf=TEAM_NAMES)), os.path.join(L.ROOT, "site"))
dump("story.json", story)
dump("scorecard.json", scorecard.cards(C, DONE))
# Chase odds for the calculator: [season][overs gone][wickets down][runs needed], in steps of 0.4%.
T = np.stack([C["final"].chase_table(s["first"]) for s in seasons])
np.round(T * 250).astype(np.uint8).tofile(os.path.join(OUT, "chase.bin"))

if __name__ == "__main__":
    print(story["volume"], story["defend180"])
    print(forecast, toss, sep="\n")
    for k, v in story["boards"].items(): print(k, [(r["n"], r["v"][{"runs":1,"true":6,"batWpa":7,"wkts":3,"saved":5,"bowlWpa":7}[k]]) for r in v])
    for t in (161, 181, 201, 221): print("chase", t, {s["y"]: round(float(T[i, 0, 0, t - 1]), 2) for i, s in enumerate(seasons) if s["y"] % 6 == 4 or i in (0, 1, len(seasons) - 1)})
    print(story["comebacks"], [min(line[c]) for c in line])
    print([(s["y"], s["cap"], s["wkts"]) for s in seasons])
    for n in ("V Kohli", "JJ Bumrah", "SP Narine", "AD Russell"):
        p = next(p for p in players if p["n"] == n); print(n, p["m"], p["t"], [players[i]["n"] for i in p["like"]])
