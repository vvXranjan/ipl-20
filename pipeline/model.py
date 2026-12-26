"""Baselines the ball-level model has to beat, plus the evaluation report."""
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 20
# "raw" hands the scoring environment to the trees directly, which lets them
# memorise individual seasons. "relative" only shows them the match state measured
# against that environment. train.py picks between them on 2021-23 validation data.
MONO = {"raw": {0: [0, 1, 1, 1, -1], 1: [-1, 1, 1, -1, 1]},
        "relative": {0: [0, 1, 1], 1: [1, 0, 1, -1]}}
NAMES = {0: ["balls_left", "wkts_left", "vs_par"],
         1: ["vs_par", "balls_left", "wkts_left", "rrr_vs_env"]}


def environment(matches, window=60):
    """Average first-innings total of the previous `window` full matches. No look-ahead."""
    env, hist = [], []
    for m in matches:
        env.append(np.mean(hist[-window:]) if len(hist) >= 10 else 160.0)
        if m["max_balls"] == 120 and not m["dls"] and m["result"] != "no result":
            hist.append(m["scores"][0][0])
    return np.array(env)


def par_curve(D):
    """Share of a first-innings total typically scored after n legal balls."""
    s = np.zeros(121)
    ok = D["inn"] == 0
    for b in range(1, 121):
        q = ok & (D["b1"] == b)
        s[b] = D["s1"][q].mean()
    s = np.maximum.accumulate(s)
    return s / s[120]


def features(inn, score, wkts, balls, max_balls, target, env, par, kind="relative"):
    left = np.maximum(max_balls - balls, 0)
    wl = 10 - wkts
    # A shortened innings is read as a 20-over one played at the same proportion.
    done = env * par[np.clip(np.floor(balls * 120 / max_balls + .5).astype(int), 0, 120)] * (max_balls / 120)
    if inn == 0:
        cols = [left, wl, score - done] if kind == "relative" else [left, wl, score, score - done, env]
        return np.column_stack(cols).astype(float)
    need = np.maximum(target - score, 0)
    rrr = np.minimum(need * 6 / np.maximum(left, 1), 99)
    ahead = (env * (max_balls / 120) - done) - need
    cols = [ahead, left, wl, rrr / (env / 20)] if kind == "relative" else [need, left, wl, rrr, env]
    return np.column_stack(cols).astype(float)


def gbm(inn, kind="relative"):
    return HistGradientBoostingClassifier(
        max_iter=120, learning_rate=0.05, max_leaf_nodes=12, min_samples_leaf=400,
        l2_regularization=20.0, monotonic_cst=MONO[kind][inn], random_state=SEED)


def logit(inn, kind="relative"):
    return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500))


def logloss(y, p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def report(y, p, groups):
    ll, br = logloss(y, p), (p - y) ** 2
    ug, gi = np.unique(groups, return_inverse=True)
    n, bs = np.bincount(gi), np.bincount(gi, br)
    rng = np.random.default_rng(SEED)
    boots = [bs[k].sum() / n[k].sum() for k in rng.integers(0, len(ug), (1000, len(ug)))]
    bins = np.clip((p * 10).astype(int), 0, 9)
    cal = [[float(p[bins == k].mean()), float(y[bins == k].mean()), int((bins == k).sum())]
           for k in range(10) if (bins == k).sum() > 50]
    ece = sum(c[2] * abs(c[0] - c[1]) for c in cal) / len(p)
    return dict(logloss=float(ll.mean()), brier=float(br.mean()), brier_ci=[float(x) for x in np.percentile(boots, [2.5, 97.5])],
                acc=float(((p > .5) == y).mean()), ece=float(ece), cal=cal, n=len(y), matches=len(ug))
