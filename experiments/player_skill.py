"""Does knowing the players improve the odds? The rule and the answer are in player-skill.md.

    .venv/bin/python experiments/player_skill.py      # about two minutes

Not part of the site: the test failed, so the live model does not use any of this.
"""
import os, sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "pipeline")]
import numpy as np
from sklearn.linear_model import LogisticRegression
import ballsim as B, model as M, skill as K, train as T

D, mm, inn, y = T.D, T.mm, T.D["inn"], T.y_all
left = np.maximum(T.maxb[mm] - D["b0"], 1)
TUNE, TEST = range(2013, 2019), range(2019, 2027)
GRID = [(years, pull) for years in (1, 2, 4) for pull in (60, 120, 240)]


def current(yr):
    """The live model for one season: uncalibrated odds for its training balls, final odds for the season."""
    tr, te = T.S < yr, (T.S == yr) & T.scored
    b = T.sim().fit(tr)
    return yr, b.raw((tr & T.usable[mm] & (D["w0"] < 10) & T.scored) | te), b.predict(te)


def inputs(setting): return setting, K.inputs(T.matches, D, T.maxb, *setting)


def with_skill(base, years, X, cols):
    """Refit only the calibration step, with the skill columns added. Returns ball numbers, live odds, new odds."""
    ix, now, new = [], [], []
    for yr, raw, live in base:
        if yr not in years: continue
        te, tr, p = (T.S == yr) & T.scored, (T.S < yr) & T.scored & T.usable[mm] & (D["w0"] < 10), np.full(len(mm), np.nan)
        for i in (0, 1):
            c = [k for k in cols if i == 0 or k < 2]              # a chase has nothing after it
            f = lambda q: np.column_stack([B.stack(raw[q], left[q]), X[q][:, c]])
            a, b = tr & (inn == i), te & (inn == i)
            p[b] = LogisticRegression(C=100.0, max_iter=500).fit(f(a), y[a]).predict_proba(f(b))[:, 1]
        ix.append(np.where(te)[0]); now.append(live[te]); new.append(p[te])
    return map(np.concatenate, (ix, now, new))


def margin(ix, now, new):
    """Mean change in log loss, with a 95% interval from resampling whole matches."""
    d = M.logloss(y[ix], new) - M.logloss(y[ix], now)
    _, g = np.unique(mm[ix], return_inverse=True); n, t = np.bincount(g), np.bincount(g, d)
    pick = np.random.default_rng(20).integers(0, len(n), (2000, len(n)))
    return d.mean(), np.percentile(t[pick].sum(1) / n[pick].sum(1), [2.5, 97.5])


def no_look_ahead():
    """Rewriting every ball from match 300 on must not change any input up to that match's last ball."""
    cut, at, after = np.searchsorted(D["m"], [320, 300, 301])
    a = {k: v[:cut] for k, v in D.items()}; b = {k: v.copy() for k, v in a.items()}
    b["r"][at:] = 6; b["tot"][at:] = 6; b["wk"][at:] = 0; b["bw"][at:] = False
    X, Z = (K.inputs(T.matches[:320], q, T.maxb[:320], 2, 120) for q in (a, b))
    assert np.array_equal(X[:after], Z[:after]) and not np.array_equal(X[after:], Z[after:])


if __name__ == "__main__":
    no_look_ahead()
    with ProcessPoolExecutor(min(5, os.cpu_count() or 1), mp_context=get_context("spawn")) as ex:
        base, X = ex.map(current, [*TUNE, *TEST]), ex.map(inputs, GRID)
        base, X = list(base), dict(X)
    loss = {}
    for s in GRID:
        ix, now, new = with_skill(base, TUNE, X[s], (0, 1, 2, 3)); loss[s] = M.logloss(y[ix], new).mean()
        print(f"2013-18  fade {s[0]} years, pull {s[1]:3} balls: {loss[s]:.6f} (live model {M.logloss(y[ix], now).mean():.6f})")
    best = min(loss, key=loss.get); print("chosen", best)
    for name, cols in (("batters and bowlers", (0, 1, 2, 3)), ("batters only", (0, 2)), ("bowlers only", (1, 3))):
        ix, now, new = with_skill(base, TEST, X[best], cols)
        for part, q in (("both innings", inn[ix] >= 0), ("first innings", inn[ix] == 0), ("chase", inn[ix] == 1)):
            d, ci = margin(ix[q], now[q], new[q]); a, b = (M.report(y[ix][q], p[q], mm[ix][q]) for p in (now, new))
            print(f"2019-26  {name:19} {part:13} log loss {a['logloss']:.4f} -> {b['logloss']:.4f}, change {d:+.4f} [{ci[0]:+.4f}, {ci[1]:+.4f}], calibration gap {a['ece'] * 100:.1f} -> {b['ece'] * 100:.1f}")
