"""The live model's forecast for every IPL ball, each season from earlier seasons only, in the order load.py keeps them."""
import multiprocessing as mp, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "pipeline"))


def one(yr):
    import train as T
    t = (T.S == yr) & T.scored; return t, T.sim().fit(T.S < yr).predict(t)


def save(path):
    import train as T, engine as E
    P = np.full(len(T.S), np.nan)
    with mp.get_context("spawn").Pool(4) as p:
        for t, v in p.imap_unordered(one, range(2014, 2027)): P[t] = v[t]
    mine = {T.matches[j]["id"]: P[T.D["m"] == j] for j in range(len(T.matches))}; out = [mine[m["id"]] for m in E.ms if m["comp"] == "ipl"]
    assert [len(v) for v in out] == [E.edge[j + 1] - E.edge[j] for j, m in enumerate(E.ms) if m["comp"] == "ipl"]
    np.save(path, np.concatenate(out))
