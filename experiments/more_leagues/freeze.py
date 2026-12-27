"""Freeze the design chosen in ../more-leagues.md as a challenger for the coming season, after load.py and run.py:

    .venv/bin/python experiments/more_leagues/freeze.py test     # replay 2026 with the frozen form of the model and compare
    .venv/bin/python experiments/more_leagues/freeze.py 2027     # write frozen/2027-challenger.json, never over an existing one
"""
import copy, datetime, glob, hashlib, json, os, pickle, sys
import engine as E, numpy as np, ballsim as B, challenger as H, run as R
from engine import S, d, ms, mm, inn, SE, year, comp, edge, env, c, D
ROOT = os.path.dirname(os.path.dirname(E.HERE)); ALL = ("bat", "bowl", "ven")
sys.path.insert(0, os.path.join(ROOT, "pipeline")); import load as L; CODE = {f"ipl|{n}": k for k, n in L.NAMES.items()}


def game(j):
    m = ms[j]; z = slice(edge[j], edge[j + 1]); b = {n: D[n][z] for n in ("bat", "bowl", "non", "inn", "s0", "w0", "b0")}; b["c"] = c[z]; t = tuple(CODE.get(t, t) for t in (m["t1"], m["t2"]))
    return dict(m, ground=m["venue"], xi=(m["players"][m["t1"]], m["players"][m["t2"]])), t, b, env[j], float(m["winner"] == m["t1"]) if d["decided"][j] else None, comp[j] == "ipl" and bool(d["decided"][j])


def states(stops):
    """Run the challenger's own bookkeeping over every match ever, checking each line against the experiment's."""
    with E.mp.get_context("fork").Pool(5) as p: P = np.zeros((len(c), 7)); [P.__setitem__(q, v) for r in p.imap_unordered(E._expect, np.unique(SE)) for q, v in r]
    st = H.empty(np.bincount(c, minlength=7) / len(c)); usual, keep, worst = {}, {}, 0.
    for j in range(len(ms)):
        if j in stops: keep[j] = copy.deepcopy(dict(st, usual=usual["ipl"], every=dict(usual), elo={t: v for t, v in st["elo"].items() if t in CODE.values()}))
        m, t, b, _, won, _ = game(j); st["usual"] = usual.get(comp[j], H.empty(st["share"])["usual"]); sides, ground, _ = H.before(st, m, t); ref = E.LINE[j]
        worst = max([worst, abs(ground - ref[2]).max()] + [abs(x - y).max() for i in (0, 1) for x, y in zip(sides[i], ref[i])])
        H.after(st, m, t, b, P[edge[j]:edge[j + 1]], won); usual[comp[j]] = st["usual"]
    keep[len(ms)] = dict(st, usual=usual["ipl"], elo={t: v for t, v in st["elo"].items() if t in CODE.values()}); print(f"ratings over {len(ms)} matches agree with the experiment to {worst:.1e}"); return keep


def replay(F, todo, drift):
    """H.season, with each league keeping its own scoring drift as in the experiment"""
    st, out, drift = copy.deepcopy(F["state"]), {}, dict(drift)
    for j in todo:
        m, t, b, e, won, wanted = game(j); e = np.round(e / 3) * 3; st["usual"] = drift.get(comp[j], H.empty(st["share"])["usual"]); known = H.before(st, m, t)
        if wanted: out[j] = H.forecast(F, st, known, m, b, e)
        H.after(st, m, t, b, H.average(F["base"], b, m, e), won); drift[comp[j]] = st["usual"]
    return out


def model(yr, st):
    M = E.learn((yr, ALL, 1))[1]; R.final("players", ("form",), [yr]); w = R.final.coef
    return dict(season=yr, ball=[x.tolist() for x in M["co"]], base=[B.fit(E.base(i, q), c[q]).tolist() for i in (0, 1) for q in [E.balls(yr, i)]], spread=float(M["s"]), carry=float(M["r"]), calibration=[w[:4].tolist(), w[4:8].tolist()], form=float(w[8]), state=H.pack(st))


if __name__ == "__main__":
    with open(S + "/r.pkl", "rb") as f: E.NOW, E.LINE = pickle.load(f)
    if sys.argv[1] == "test":
        j0 = int(np.where(year == 2026)[0][0]); st = states({j0})[j0]; drift = st.pop("every"); F = H.unpack(json.loads(json.dumps(model(2026, st)))); Q = R.final("players", ("form",), [2026]); want = np.where((comp == "ipl") & (year == 2026) & d["decided"])[0]
        for name, todo in (("following every league", range(j0, len(ms))), ("following the IPL only", [j for j in range(j0, len(ms)) if comp[j] == "ipl"])):
            todo = [j for j in todo if j <= want[-1]]; out = replay(F, todo, drift); p = np.concatenate([out[j] for j in want]); z = np.concatenate([np.arange(edge[j], edge[j + 1]) for j in want])
            print(f"{name}: {len(want)} IPL matches, gap from the experiment at most {abs(p - Q[z]).max():.1e}, average {abs(p - Q[z]).mean():.1e}, log loss {R.ll(p, E.y[z]).mean():.4f} against {R.ll(Q[z], E.y[z]).mean():.4f}")
    else:
        yr = int(sys.argv[1]); path = os.path.join(ROOT, "frozen", f"{yr}-challenger.json")
        if os.path.exists(path): sys.exit(f"{path} exists. A frozen model is never replaced.")
        if datetime.date.today().year >= yr or year.max() >= yr: sys.exit(f"Too late to freeze a model for {yr}.")
        files = [os.path.join(ROOT, "data", "ipl_json.zip")] + sorted(glob.glob(os.path.join(ROOT, "data", "leagues", "*.zip"))); sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
        J = dict(season=yr, frozen=datetime.date.today().isoformat(), through=max(m["date"] for m in ms), matches=len(ms), data={os.path.basename(p): sha(p) for p in files}); J.update(model(yr, states(())[len(ms)]))
        J = json.loads(json.dumps(J)); J["check"] = H.example(H.unpack(J))
        with open(path, "w", encoding="utf-8", newline="\n") as f: json.dump(J, f, separators=(",", ":")); f.write("\n")
        print(path, round(os.path.getsize(path) / 1e6, 2), "MB", sha(path))
