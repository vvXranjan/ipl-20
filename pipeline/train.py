"""Evaluate, choose and cross-fit the win-probability model. Writes data/cache.pkl.

Evaluation is rolling: each season from 2013 on is predicted by models that
have only seen earlier seasons, the way the model would have been used at the time.
"""
import os, pickle, time
from multiprocessing import get_context
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import load as L, model as M, ballsim as B

t0 = time.time()
matches, D, names = L.load()
env, par = M.environment(matches), M.par_curve(D)
mm, S = D["m"], D["season"]
maxb = np.array([m["max_balls"] for m in matches]); tgt = np.array([m["target"] or 0 for m in matches])
usable = np.array([m["result"] != "no result" and not m["dls"] and len(m["scores"]) == 2 for m in matches])
decided = usable & np.array([m["winner"] is not None for m in matches])
second_won = np.array([m["winner"] == m["t2"] for m in matches])
sim = lambda anchored=True: B.BallModel(D, env, maxb, tgt, usable, second_won, decided, anchored)
y_all = np.where(D["inn"] == 1, second_won[mm], ~second_won[mm]).astype(float)
scored = decided[mm]


def forward(yr):
    tr, te = S < yr, (S == yr) & scored
    out = {"sim": sim().fit(tr).predict(te)[te], "sim_free": sim(False).fit(tr).predict(te)[te]}
    for nm in ("gbm", "logit", "constant"): out[nm] = np.zeros(te.sum())
    for inn in (0, 1):
        q = np.where((D["inn"] == inn) & scored)[0]; k = mm[q]
        X = M.features(inn, D["s0"][q], D["w0"][q], D["b0"][q], maxb[k], tgt[k], env[k], par)
        a, b, here = tr[q], te[q], D["inn"][te] == inn
        for nm, mk in (("gbm", M.gbm), ("logit", M.logit)):
            out[nm][here] = mk(inn).fit(X[a], y_all[q][a]).predict_proba(X[b])[:, 1]
        out["constant"][here] = y_all[q][a].mean()
    return np.where(te)[0], out


def fold(y):
    """Score one season with a model that never saw it."""
    return y, sim().fit(S != y).predict((S == y) & usable[mm])


if __name__ == "__main__":
    for t in L.NEW: print(f"::warning title=New team name::{t} is not in FRANCHISE in pipeline/load.py, so it gets its own page. If this is a renamed team, add it there.")
    # A season joins the test once ten of its matches have a result the model can be scored on.
    n_scored = {int(y): len(np.unique(mm[(S == y) & scored])) for y in np.unique(S)}
    tested = [y for y in n_scored if y >= 2013 and n_scored[y] >= 10]
    with ProcessPoolExecutor(min(int(os.environ.get("WORKERS", 5)), os.cpu_count() or 1), mp_context=get_context("spawn")) as ex:
        res = list(ex.map(forward, tested))
        print("rolled", round(time.time() - t0, 1), "s")
        wp = np.full(len(mm), np.nan)
        for y, p in ex.map(fold, np.unique(S)): wp[S == y] = p[S == y]
    ix = np.concatenate([r[0] for r in res]); P = {k: np.concatenate([r[1][k] for r in res]) for k in res[0][1]}
    metrics = {}
    for i in (0, 1):
        q = D["inn"][ix] == i
        metrics[i] = {nm: M.report(y_all[ix][q], p[q], mm[ix][q]) for nm, p in P.items()}
        for nm, r in metrics[i].items():
            ll = M.logloss(y_all[ix][q], P[nm][q]); s = S[ix][q]
            r["bySeason"] = {int(y): round(float(ll[s == y].mean()), 4) for y in np.unique(s)}
            late, tail = s >= tested[-3], D["w0"][ix][q] >= 8
            print("chase" if i else "first", f"{nm:9}", *(f"{k} {r[k]:.4f}" for k in ("logloss", "brier", "acc", "ece")), f"| last 3 seasons {ll[late].mean():.4f} | 8+ down {ll[tail].mean():.4f}")
        # Is the margin over logistic regression real? Resample whole matches.
        y, k = y_all[ix][q], mm[ix][q]; d = M.logloss(y, P["sim"][q]) - M.logloss(y, P["logit"][q])
        _, g = np.unique(k, return_inverse=True); n, t = np.bincount(g), np.bincount(g, d)
        pick = np.random.default_rng(20).integers(0, len(n), (2000, len(n)))
        metrics[i]["sim"]["vsLogit"] = [float(d.mean())] + [float(x) for x in np.percentile(t[pick].sum(1) / n[pick].sum(1), [2.5, 97.5])]
        print("sim minus logit", metrics[i]["sim"]["vsLogit"])
    final = sim().fit(np.ones(len(mm), bool))
    print("cross-fitted", round(time.time() - t0, 1), "s, missing", int(np.isnan(wp[usable[mm]]).sum()))
    slim = B.BallModel.__new__(B.BallModel); slim.coef, slim.cal = final.coef, final.cal
    with open(os.path.join(L.ROOT, "data", "cache.pkl"), "wb") as f:
        pickle.dump(dict(matches=matches, D=D, names=names, env=env, par=par, wp=wp, metrics=metrics, final=slim, usable=usable, teams=(L.FRANCHISE, L.NAMES)), f)
