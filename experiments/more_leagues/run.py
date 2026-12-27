"""Reproduce ../more-leagues.md, after leagues_fetch.py and load.py

    .venv/bin/python experiments/more_leagues/run.py           # design matches: other leagues, 2014 to 2021
    .venv/bin/python experiments/more_leagues/run.py check     # the final check of the chosen design
"""
import collections, os, sys
import engine as E, numpy as np, ballsim as B
from engine import S, d, ms, mm, inn, SE, y, left, comp, year, c
from sklearn.linear_model import LogisticRegression
ALL = ("bat", "bowl", "ven"); DESIGNS = {"plain": ((), 0), "pace": ((), 1), "venue": (("ven",), 1), "players": (ALL, 1)}
other = comp != "ipl"


def ll(p, t): p = np.clip(p, 1e-4, 1 - 1e-4); return -(t * np.log(p) + (1 - t) * np.log(1 - p))
def gap(p, t): b = np.clip((p * 10).astype(int), 0, 9); return sum(abs(p[b == k].sum() - t[b == k].sum()) for k in range(10)) / len(p) * 100


def show(name, Q, L, t):
    """Q against L on balls t, resampling whole matches"""
    t = t & np.isfinite(Q) & np.isfinite(L); e = ll(Q[t], y[t]) - ll(L[t], y[t]); _, g = np.unique(mm[t], return_inverse=True); n, s = np.bincount(g), np.bincount(g, e)
    k = np.random.default_rng(20).integers(0, len(n), (2000, len(n))); lo, hi = np.percentile(s[k].sum(1) / n[k].sum(1), [2.5, 97.5]); a, b = t & (inn == 0), t & (inn == 1)
    print(f"{name:24} all {ll(Q[t], y[t]).mean():.4f} first {ll(Q[a], y[a]).mean():.4f} chase {ll(Q[b], y[b]).mean():.4f} | {e.mean():+.4f} [{lo:+.4f},{hi:+.4f}] | gap {gap(Q[a], y[a]):.1f} {gap(Q[b], y[b]):.1f} n{len(n)}", flush=True)


def features():
    """team form and home ground, from earlier matches only"""
    elo, last, played = collections.defaultdict(float), {}, collections.defaultdict(collections.Counter); form, home = np.zeros(len(ms)), np.zeros(len(ms))
    at = lambda t, m: played[t][m["city"]] / max(sum(played[t].values()), 1) > .3
    for k, m in enumerate(ms):
        a, b = m["t1"], m["t2"]
        for t in (a, b):
            if last.get(t, m["season"]) != m["season"]: elo[t] *= .6
            last[t] = m["season"]
        form[k] = elo[a] - elo[b]; home[k] = float(at(a, m)) - float(at(b, m))
        if d["decided"][k]: u = .12 * ((m["winner"] == a) - 1 / (1 + np.exp(-form[k]))); elo[a] += u; elo[b] -= u
        for t in (a, b): played[t][m["city"]] += 1
    w = np.where(inn == 0, (left + 120) / 240, -left / 120); return {"form": form[mm] * w, "home": home[mm] * w}


F = features()
def final(name, extra=(), yrs=range(2014, 2027)):
    """the final correction, fitted on forecasts for earlier years"""
    A = np.load(f"{S}/{name}.npy").astype(float); Q = np.full(len(c), np.nan)
    def f(q):
        b = np.column_stack([np.ones(q.sum()), B.stack(A[q], left[q])]); i = inn[q][:, None]; return np.column_stack([b * (i == 0), b * (i == 1)] + [F[e][q] for e in extra])
    for yr in yrs:
        a, t = np.isfinite(A) & (SE < yr), np.isfinite(A) & (SE == yr); m = LogisticRegression(C=100., max_iter=800, fit_intercept=False).fit(f(a), y[a])
        if t.any(): Q[t] = m.predict_proba(f(t))[:, 1]
    final.coef = m.coef_[0]; final.w = final.coef[8:].round(2); return Q


if __name__ == "__main__":
    for n, a in DESIGNS.items():
        if not os.path.exists(f"{S}/{n}.npy"): E.forecast(n, *a)
    if len(sys.argv) == 1:
        Y = range(2014, 2022); t = other[mm] & np.isin(SE, list(Y)); P = final("plain", (), Y); show("base", P, P, t)
        for n in DESIGNS:
            for extra in ((), ("form", "home")):
                if n == "plain" and not extra: continue
                Q = final(n, extra, Y); show(n + (" + form + home" if extra else ""), Q, P, t); e = ll(Q, y) - ll(P, y)
                print("     ", {int(yr): round(float(np.nanmean(e[t & (SE == yr)])) * 1000, 1) for yr in Y}, *(final.w if extra else ()))
    else:
        Q, P = final("players", ("form",)), final("plain"); fresh = other[mm] & (SE >= 2022)
        print("Rule 1, other leagues from 2022"); show("base", P, P, fresh); show("chosen", Q, P, fresh); e = ll(Q, y) - ll(P, y)
        print("     ", {int(yr): round(float(np.nanmean(e[fresh & (SE == yr)])) * 1000, 1) for yr in range(2022, 2027)})
        show("without Mushtaq Ali", Q, P, fresh & (comp[mm] != "sma"))
        for g in sorted(set(comp[other]) - {"t20i"}): show("   " + g, Q, P, fresh & (comp[mm] == g)) if (fresh & (comp[mm] == g) & np.isfinite(Q)).any() else None
        live = np.full(len(c), np.nan)                 # the live model, trained on the IPL alone
        if not os.path.exists(S + "/live.npy"):
            import live as V; V.save(S + "/live.npy")
        live[~other[mm]] = np.load(S + "/live.npy"); ipl = ~other[mm] & (SE >= 2014)
        print("Rule 2, the IPL"); show("live", live, live, ipl); show("chosen", Q, live, ipl); show("base", P, live, ipl); e = ll(Q, y) - ll(live, y)
        print("     ", {int(yr): round(float(np.nanmean(e[ipl & (SE == yr)])) * 1000, 1) for yr in range(2014, 2027)})
        show("live, 2021 to 2026", live, live, ipl & (SE >= 2021)); show("chosen, 2021 to 2026", Q, live, ipl & (SE >= 2021)); show("base, 2021 to 2026", P, live, ipl & (SE >= 2021))
