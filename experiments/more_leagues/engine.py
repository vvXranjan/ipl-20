"""One exact calculation per match, trained on every league. The maths is that of ../better_model/engine.py."""
import collections, multiprocessing as mp, os, pickle, sys, time
from datetime import date
import numpy as np
os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(HERE, "cache"); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "pipeline"))
import ballsim as B
from sklearn.linear_model import LogisticRegression
with open(S + "/d.pkl", "rb") as f: d = pickle.load(f)
D, ms, c = d["D"], d["ms"], d["c"]; mm, inn, SE = D["m"], D["inn"], D["season"]
env = np.round(d["env"] / 3) * 3; left = np.maximum(d["maxb"][mm] - D["b0"], 1); need = d["tgt"][mm] - D["s0"]
ok = d["usable"][mm] & (D["w0"] < 10) & ((need > 0) | (inn == 0)); comp = np.array([m["comp"] for m in ms]); year = np.array([m["season"] for m in ms])
y = np.where(inn == 1, d["second"][mm], ~d["second"][mm]).astype(float); edge = np.searchsorted(mm, np.arange(len(ms) + 1)); day = np.array([date.fromisoformat(m["date"]).toordinal() for m in ms])
YEARS = range(2010, 2027); G = np.arange(-.3, .31, .15); SM = 300; N = np.arange(SM + 1); B0 = (12, 16); CAP = 400_000
base = lambda i, q: B.design(D["w0"][q], left[q], env[mm[q]], need[q] if i else None)


def sample(q, n=CAP): return q if len(q) <= n else np.sort(np.random.default_rng(20).choice(q, n, replace=False))
def balls(yr, i): return sample(np.where(ok & (inn == i) & (SE < yr))[0])


# ---------- ratings: observed against expected outcomes, earlier matches only ----------
def _expect(yr):
    out = []
    for i in (0, 1):
        q = np.where((SE == yr) & (inn == i))[0]; a = balls(max(yr, 2010), i); out.append((q, B.probs(B.fit(base(i, a), c[a]), base(i, q)).astype(np.float32)))
    return out


def ratings():
    P = np.zeros((len(c), 7), np.float32)
    with mp.get_context("fork").Pool(5) as p:
        for r in p.imap_unordered(_expect, np.unique(SE)):
            for q, v in r: P[q] = v
    share = np.bincount(c, minlength=7) / len(c); Y = np.eye(7, dtype=np.float32)[c]
    usual = collections.defaultdict(lambda: np.ones((2, 7)) * 1000 * share); tabs = {n: (collections.defaultdict(lambda: np.zeros(7)), collections.defaultdict(lambda: np.zeros(7)), {}, h, k) for n, h, k in (("bat", 4, 60), ("bowl", 4, 250), ("ven", 5, 1500))}
    now = {n: np.zeros((len(c), 7), np.float32) for n in tabs}; place, load, line = {}, {}, []
    def get(n, p, k):
        O, E, last, h, pull = tabs[n]; f = .5 ** ((day[k] - last[p]) / (365.25 * h)) if p in last else 1.
        return np.log((O[p] * f + pull * share) / (E[p] * f + pull * share)) if p in last else np.zeros(7)
    for k, m in enumerate(ms):
        a, b = edge[k], edge[k + 1]; u = usual[m["comp"]]; drift = u[0] / u[1]; xi = [m["players"][m["t1"]], m["players"][m["t2"]]]; rec = []
        who = {"bat": D["bat"][a:b], "bowl": D["bowl"][a:b], "ven": np.repeat(m["venue"], b - a)}
        for i in (0, 1):
            order = sorted(xi[i], key=lambda p: place.get(p, 9.))[:11]; w = np.array([load.get(p, 0.) for p in xi[1 - i]]); w = w if w.sum() else w + 1
            rec.append((np.array([get("bat", p, k) for p in order]), w / w.sum() @ np.array([get("bowl", p, k) for p in xi[1 - i]])))
        line.append(rec + [get("ven", m["venue"], k)])
        for n in tabs:
            O, E, last, h, _ = tabs[n]
            for p in np.unique(who[n]):
                z = np.where(who[n] == p)[0] + a; now[n][z] = get(n, p, k); f = .5 ** ((day[k] - last[p]) / (365.25 * h)) if p in last else 1.
                O[p] = O[p] * f + Y[z].sum(0); E[p] = E[p] * f + (P[z] * drift).sum(0); last[p] = day[k]
        for i in (0, 1):
            z = np.where(inn[a:b] == i)[0] + a
            if not len(z): continue
            pos, cnt = {}, collections.Counter(D["bowl"][z].tolist())
            for r in z:
                for p in (D["bat"][r], D["non"][r]): pos.setdefault(p, len(pos) + 1)
            for p, at in pos.items(): place[p] = .8 * place[p] + .2 * at if p in place else at
            for p in xi[1 - i]: load[p] = .8 * load[p] + .2 * cnt[p] if p in load else cnt[p]
        u *= .985; u[0] += Y[a:b].sum(0); u[1] += P[a:b].sum(0)
    with open(S + "/r.pkl", "wb") as f: pickle.dump((now, line), f)


# ---------- the calculation ----------
CR = np.zeros((10, 11))
for w in range(10):
    CR[w, w + 1] = .5; r = .5
    for j in range(w, -1, -1): CR[w, j] += r * (.5 if j else 1); r *= .5
def probs(z): e = np.exp(z - z.max(-1, keepdims=True)); return e / e.sum(-1, keepdims=True)
def gauss(mean, s): p = np.exp(-.5 * ((G[:, None] - np.atleast_1d(mean)[None]) / max(s, 1e-3)) ** 2) + 1e-300; return p / p.sum(0)


def table(i, co, e, k, off, end=None):
    """i=1: V[pace, balls left, wickets left, runs needed]. i=0: the same by runs scored, given what each total is worth."""
    T = np.zeros((len(G), 121, 11, SM + 1), np.float32); down = 10 - np.arange(1, 11); tl = ((k + G)[:, None] * B.TILT)[:, None, None]
    if i: T[..., 0] = 1; T[:, 0, :, 1] = T[:, :, 0, 1] = .5
    else: T[:, 0] = end[:, None]; T[:, :, 0] = end[:, None]
    ix = {r: np.maximum(N - r, 0) if i else np.minimum(N + r, SM) for r in (1, 2, 4, 6)}
    for l in range(1, 121):
        X = B.design(down[:, None], np.full((10, SM + 1), l), e, N[None].repeat(10, 0)) if i else B.design(down, np.full(10, l), e)[:, None]
        p = probs((co[:, 0] + X @ co[:, 1:B0[i]].T + off[:, None])[None] + tl).astype(np.float32); pv = T[:, l - 1]
        fx = p[..., 0] * pv[:, :-1] + p[..., 1] * pv[:, 1:]
        for j, r in ((2, 1), (3, 2), (4, 4), (5, 6)): fx = fx + p[..., j] * pv[:, 1:][..., ix[r]]
        cu = fx / (1 - p[..., 6])
        for _ in range(4):
            cu = fx + p[..., 6] * cu[..., ix[1]]
            if i: cu[..., 0] = 1
        T[:, l, 1:] = cu
    return T


def feats(i, q, use): return np.column_stack([base(i, q)] + [NOW[n][q] for n in ("bat", "bowl", "ven") if n in use]).astype(float)
def seen(M, i, q, use):
    """log chance of each ball that was bowled, at each pace"""
    z = M["co"][i][:, 0] + feats(i, q, use) @ M["co"][i][:, 1:].T; k = np.array([M["k"][e] for e in env[mm[q]]]); o = np.empty((len(q), len(G)))
    for j, g in enumerate(G): o[:, j] = np.log(probs(z + (k + g)[:, None] * B.TILT)[np.arange(len(q)), c[q]])
    return o


def learn(a):
    yr, use, pace = a; M = dict(co=[], s=.001, r=0.)
    for i in (0, 1): q = balls(yr, i); m = LogisticRegression(C=1., max_iter=150, tol=1e-3).fit(feats(i, q, use), c[q]); M["co"].append(np.column_stack([m.intercept_, m.coef_]))
    M["k"] = {e: B.anchor(M["co"][0][:, :12], e) for e in np.unique(env[year <= yr])}
    if pace:
        t = sample(np.where(d["usable"] & (year < yr))[0], 1500); L = []
        for i in (0, 1):
            q = np.where(ok & (inn == i) & np.isin(mm, t))[0]; x = np.zeros((len(ms), len(G))); np.add.at(x, mm[q], seen(M, i, q, use)); L.append(x[t])
        best = None
        for s in (.02, .06, .1, .14, .18, .22):
            u = np.exp(L[0] - L[0].max(1, keepdims=True)) * gauss(0, s)[:, 0]
            for r in (0, .3, .5, .7, .9):
                v = np.log(((u @ gauss(r * G, s * (1 - r * r) ** .5).T) * np.exp(L[1] - L[1].max(1, keepdims=True))).sum(1)).sum()
                if best is None or v > best[0]: best = (v, s, r)
        M["s"], M["r"] = best[1:]
    return yr, M


def match(a):
    j, use = a; M = MODELS[year[j]]; e = env[j]; k = M["k"][e]; q = np.arange(edge[j], edge[j + 1]); bat, _ = LINE[j][0], 0
    def off(i):
        o, at = np.zeros((10, 7)), B0[i]
        for n in ("bat", "bowl", "ven"):
            if n not in use: continue
            A = M["co"][i][:, at:at + 7]; at += 7
            o += (CR[10 - np.arange(1, 11)][:, :len(LINE[j][i][0])] @ LINE[j][i][0] if n == "bat" else np.repeat((LINE[j][i][1] if n == "bowl" else LINE[j][2])[None], 10, 0)) @ A.T
        return o
    s, r = M["s"], M["r"]; C = gauss(r * G, max(s * (1 - r * r) ** .5, .001)); V = table(1, M["co"][1], e, k, off(1))
    U = table(0, M["co"][0], e, k, off(0), 1 - np.einsum("hg,hn->gn", C, V[:, d["maxb"][j], 10][:, np.minimum(N + 1, SM)])); out = np.full(len(q), np.nan, np.float32); pr = gauss(0, s)[:, 0]
    for i, T in ((0, U), (1, V)):
        z = q[inn[q] == i]; w = np.vstack([np.zeros(len(G)), np.cumsum(seen(M, i, z, use), 0)]); w = np.exp(w - w.max(1, keepdims=True)) * pr; w /= w.sum(1, keepdims=True)
        out[z - q[0]] = (w[:-1] * T[:, left[z], np.clip(10 - D["w0"][z], 0, 10), np.clip(need[z], 0, SM) if i else np.minimum(D["s0"][z], SM)].T).sum(1); pr = C @ w[-1]
    return j, out


def forecast(name, use, pace, only=None):
    """Every league match (not internationals) from 2010 on, by a model fitted on the years before it."""
    global MODELS, NOW, LINE
    with open(S + "/r.pkl", "rb") as f: NOW, LINE = pickle.load(f)
    t = time.time(); ctx = mp.get_context("fork"); todo = [j for j in np.where(d["decided"] & (comp != "t20i") & (year >= 2010))[0] if only is None or j in only]
    with ctx.Pool(4) as p: MODELS = dict(p.map(learn, [(yr, use, pace) for yr in sorted({year[j] for j in todo})[::-1]], chunksize=1))
    print(name, "fitted", round(time.time() - t), "s", {yr: (M["s"], M["r"]) for yr, M in MODELS.items() if yr % 4 == 0}, flush=True); P = np.full(len(c), np.nan, np.float32)
    with ctx.Pool(6) as p:
        for j, v in p.imap_unordered(match, [(j, use) for j in todo], chunksize=8): P[edge[j]:edge[j + 1]] = v
    print(name, len(todo), "matches", round(time.time() - t), "s", flush=True)
    if only is None: np.save(f"{S}/{name}.npy", P)
    return P
