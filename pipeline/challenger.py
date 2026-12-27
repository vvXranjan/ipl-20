"""The challenger: a second frozen model, which also knows the players, the venue, team form and the pace of the day.

Everything it learned is in frozen/<season>-challenger.json. Ratings and form follow the season's own matches, by the fixed
arithmetic below. How it was built and tested: experiments/more-leagues.md. The rules: frozen/README.md.
"""
import collections, copy
from datetime import date
import numpy as np
import ballsim as B

PULL = dict(bat=(4, 60), bowl=(4, 250), ven=(5, 1500))          # years to fade by half, balls of average play mixed in
G, SM = np.arange(-.3, .31, .15), 300; N = np.arange(SM + 1)     # pace of the day; largest score followed
SEAT = np.zeros((10, 11))                                       # who is likely to be batting, by wickets down
for w in range(10):
    SEAT[w, w + 1] = .5; r = .5
    for j in range(w, -1, -1): SEAT[w, j] += r * (.5 if j else 1); r *= .5


def soft(z): e = np.exp(z - z.max(-1, keepdims=True)); return e / e.sum(-1, keepdims=True)
def bell(mean, s): p = np.exp(-.5 * ((G[:, None] - np.atleast_1d(mean)[None]) / max(s, 1e-3)) ** 2) + 1e-300; return p / p.sum(0)
def ordinal(m): return date.fromisoformat(m["date"]).toordinal()


# ---------- what is known before a match: ratings, usual batting order, usual overs, form ----------
def empty(share): return dict(share=np.asarray(share), usual=np.ones((2, 7)) * 1000 * share, bat={}, bowl={}, ven={}, place={}, load={}, elo={})


def rating(st, kind, who, day):
    """log(observed / expected) for each outcome, older balls counting less"""
    x = st[kind].get(who); years, pull = PULL[kind]
    if x is None: return np.zeros(7)
    f = .5 ** ((day - x[0]) / (365.25 * years)); return np.log((x[1] * f + pull * st["share"]) / (x[2] * f + pull * st["share"]))


def before(st, m, teams):
    """The two sides as they stand. m needs date, season, ground and both team lists; teams are the sides in batting order."""
    day, xi = ordinal(m), m["xi"]; sides = []
    for i in (0, 1):
        order = sorted(xi[i], key=lambda p: st["place"].get(p, 9.))[:11]; w = np.array([st["load"].get(p, 0.) for p in xi[1 - i]]); w = w if w.sum() else w + 1
        sides.append((np.array([rating(st, "bat", p, day) for p in order]), w / w.sum() @ np.array([rating(st, "bowl", p, day) for p in xi[1 - i]])))
    for t in teams:
        e, last = st["elo"].get(t, (0., m["season"])); st["elo"][t] = (e * .6 if last != m["season"] else e, m["season"])
    return sides, rating(st, "ven", m["ground"], day), st["elo"][teams[0]][0] - st["elo"][teams[1]][0]


def after(st, m, teams, b, P, first_won):
    """Learn from a finished match. P holds the average outcome chances for each ball; first_won is None without a winner."""
    day = ordinal(m); Y = np.eye(7)[b["c"]]; drift = st["usual"][0] / st["usual"][1]
    for kind, who in (("bat", b["bat"]), ("bowl", b["bowl"]), ("ven", np.repeat(m["ground"], len(Y)))):
        for p in np.unique(who):
            z = who == p; x = st[kind].get(p); f = .5 ** ((day - x[0]) / (365.25 * PULL[kind][0])) if x else 1.; o, e = (x[1], x[2]) if x else (0., 0.)
            st[kind][str(p)] = (day, o * f + Y[z].sum(0), e * f + (P[z] * drift).sum(0))
    for i in (0, 1):
        z = np.where(b["inn"] == i)[0]
        if not len(z): continue
        pos, n = {}, collections.Counter(b["bowl"][z].tolist())
        for r in z:
            for p in (b["bat"][r], b["non"][r]): pos.setdefault(str(p), len(pos) + 1)
        for p, at in pos.items(): st["place"][p] = .8 * st["place"][p] + .2 * at if p in st["place"] else float(at)
        for p in m["xi"][1 - i]: st["load"][p] = .8 * st["load"][p] + .2 * n[p] if p in st["load"] else float(n[p])
    st["usual"] = st["usual"] * .985 + np.array([Y.sum(0), P.sum(0)])
    if first_won is not None:
        a, h = (st["elo"][t] for t in teams); u = .12 * (first_won - 1 / (1 + np.exp(h[0] - a[0]))); st["elo"][teams[0]], st["elo"][teams[1]] = (a[0] + u, a[1]), (h[0] - u, h[1])


# ---------- the calculation ----------
def table(i, co, e, k, off, end=None):
    """i=1: chance of winning by pace, balls left, wickets left and runs needed. i=0: the same by runs scored, given what each total is worth."""
    T = np.zeros((len(G), 121, 11, SM + 1), np.float32); down = 10 - np.arange(1, 11); tl = ((k + G)[:, None] * B.TILT)[:, None, None]
    if i: T[..., 0] = 1; T[:, 0, :, 1] = T[:, :, 0, 1] = .5
    else: T[:, 0] = end[:, None]; T[:, :, 0] = end[:, None]
    ix = {r: np.maximum(N - r, 0) if i else np.minimum(N + r, SM) for r in (1, 2, 4, 6)}; size = 16 if i else 12
    for l in range(1, 121):
        X = B.design(down[:, None], np.full((10, SM + 1), l), e, N[None].repeat(10, 0)) if i else B.design(down, np.full(10, l), e)[:, None]
        p = soft((co[:, 0] + X @ co[:, 1:size].T + off[:, None])[None] + tl).astype(np.float32); pv = T[:, l - 1]
        fx = p[..., 0] * pv[:, :-1] + p[..., 1] * pv[:, 1:]
        for j, r in ((2, 1), (3, 2), (4, 4), (5, 6)): fx = fx + p[..., j] * pv[:, 1:][..., ix[r]]
        cu = fx / (1 - p[..., 6])
        for _ in range(4):
            cu = fx + p[..., 6] * cu[..., ix[1]]
            if i: cu[..., 0] = 1
        T[:, l, 1:] = cu
    return T


def basics(b, i, z, m, e): left = np.maximum(m["max_balls"] - b["b0"][z], 1); return left, B.design(b["w0"][z], left, np.full(len(z), e), (m["target"] or 0) - b["s0"][z] if i else None)


def average(base, b, m, e):
    """Outcome chances for each ball with nobody in particular playing"""
    P = np.zeros((len(b["inn"]), 7))
    for i in (0, 1): z = np.where(b["inn"] == i)[0]; P[z] = soft(base[i][:, 0] + basics(b, i, z, m, e)[1] @ base[i][:, 1:].T)
    return P


def forecast(F, st, known, m, b, e):
    """P(batting side wins) before each ball, using only the balls already bowled"""
    sides, ground, form = known; co, day = F["ball"], ordinal(m); k = B.anchor(co[0][:, :12], e); s, r = F["spread"], F["carry"]; at = {0: 12, 1: 16}
    off = [(SEAT[10 - np.arange(1, 11)][:, :len(sides[i][0])] @ sides[i][0]) @ co[i][:, at[i]:at[i] + 7].T + sides[i][1] @ co[i][:, at[i] + 7:at[i] + 14].T + ground @ co[i][:, at[i] + 14:at[i] + 21].T for i in (0, 1)]
    C = bell(r * G, max(s * (1 - r * r) ** .5, .001)); V = table(1, co[1], e, k, off[1])
    U = table(0, co[0], e, k, off[0], 1 - np.einsum("hg,hn->gn", C, V[:, m["max_balls"], 10][:, np.minimum(N + 1, SM)]))
    out, pace = np.zeros(len(b["inn"])), bell(0, s)[:, 0]
    for i, T in ((0, U), (1, V)):
        z = np.where(b["inn"] == i)[0]; left, X = basics(b, i, z, m, e)
        X = np.column_stack([X, [rating(st, "bat", p, day) for p in b["bat"][z]], [rating(st, "bowl", p, day) for p in b["bowl"][z]], np.repeat(ground[None], len(z), 0)]); raw = co[i][:, 0] + X @ co[i][:, 1:].T
        seen = np.column_stack([np.log(soft(raw + (k + g) * B.TILT)[np.arange(len(z)), b["c"][z]]) for g in G])
        w = np.vstack([np.zeros(len(G)), np.cumsum(seen, 0)]); w = np.exp(w - w.max(1, keepdims=True)) * pace; w /= w.sum(1, keepdims=True)
        n = np.clip((m["target"] or 0) - b["s0"][z], 0, SM) if i else np.minimum(b["s0"][z], SM)
        p = (w[:-1] * T[:, left, np.clip(10 - b["w0"][z], 0, 10), n].T).sum(1); pace = C @ w[-1]
        q = np.column_stack([np.ones(len(z)), B.stack(p, left)]) @ F["calibration"][i] + F["form"] * form * (-left / 120 if i else (left + 120) / 240); out[z] = 1 / (1 + np.exp(-q))
    return out


# ---------- the frozen file ----------
def pack(st):
    r = lambda v: [float(f"{x:.6g}") for x in np.ravel(v)]
    return dict(share=np.asarray(st["share"]).tolist(), usual=st["usual"].tolist(), elo={t: list(v) for t, v in sorted(st["elo"].items())}, place={p: r(v)[0] for p, v in sorted(st["place"].items())}, load={p: r(v)[0] for p, v in sorted(st["load"].items())},
                **{k: {p: [x[0]] + r(x[1]) + r(x[2]) for p, x in sorted(st[k].items())} for k in PULL})


def unpack(J):
    F = dict(J, ball=[np.array(x) for x in J["ball"]], base=[np.array(x) for x in J["base"]], calibration=np.array(J["calibration"])); s = J["state"]
    F["state"] = dict(share=np.array(s["share"]), usual=np.array(s["usual"]), elo={t: tuple(v) for t, v in s["elo"].items()}, place=dict(s["place"]), load=dict(s["load"]),
                      **{k: {p: (x[0], np.array(x[1:8]), np.array(x[8:])) for p, x in s[k].items()} for k in PULL}); return F


def season(F, games):
    """Forecast each match in order, then learn from it. games: (match, teams, balls, average innings, first side won or None, forecast it?)"""
    st, out = copy.deepcopy(F["state"]), []
    for m, teams, b, env, won, wanted in games:
        e = np.round(env / 3) * 3; known = before(st, m, teams)
        out.append(forecast(F, st, known, m, b, e) if wanted else None); after(st, m, teams, b, average(F["base"], b, m, e), won)
    return out


def example(F):
    """Two made-up matches between rated players. Their odds are stored with the model, so a later change to the code cannot quietly change its answers."""
    who = sorted(F["state"]["bat"])[::101][:22]; grounds, games = sorted(F["state"]["ven"]), []; teams = sorted(F["state"]["elo"])[:2]
    for g in (0, 1):
        bat, bowl, non, inn, c, s0, w0, b0 = [[] for _ in range(8)]; total = 0
        for i in (0, 1):
            s = w = 0
            for x in range(120):
                if w == 10 or (i and s > total): break
                o = [1, 2, 2, 4, 1, 3, 2, 5, 2, 1, 2, 0][(x * (3 + g) + x // 7 + i) % 12]; o = 2 if o == 0 and x % 5 else o
                for v, a in zip((bat, bowl, non, inn, c, s0, w0, b0), (who[i * 11 + min(w, 10)], who[(1 - i) * 11 + 6 + x // 6 % 5], who[i * 11 + min(w + 1, 10)], i, o, s, w, x)): v.append(a)
                s += (0, 0, 1, 2, 4, 6)[o]; w += o == 0
            total = total if i else s
        m = dict(date=f"{F['season']}-04-0{g + 1}", season=F["season"], ground=grounds[g * 7], xi=(who[:11], who[11:]), max_balls=120, target=total + 1)
        games.append((m, teams, {k: np.array(v) for k, v in zip(("bat", "bowl", "non", "inn", "c", "s0", "w0", "b0"), (bat, bowl, non, inn, c, s0, w0, b0))}, 189. + 12 * g, 1. - g, True))
    return [p[::10].tolist() for p in season(F, games)]


def grade(F, C, year):
    """Odds for every ball of the season's gradable matches; the rest stay NaN. C is what train.py saves."""
    D, ms, code = C["D"], C["matches"], C["teams"][0]; games, at = [], []; edge = np.searchsorted(D["m"], np.arange(len(ms) + 1)); c = B.outcome(D)
    for k, m in enumerate(ms):
        if m["season"] != year: continue
        z = slice(edge[k], edge[k + 1]); b = {n: D[n][z] for n in ("bat", "bowl", "non", "inn", "s0", "w0", "b0")}; b["c"] = c[z]; done = bool(C["usable"][k]) and m["winner"] is not None
        games.append((dict(m, xi=(m["players"][m["t1"]], m["players"][m["t2"]])), (code[m["t1"]], code[m["t2"]]), b, C["env"][k], float(m["winner"] == m["t1"]) if done else None, done)); at.append(z)
    P = np.full(len(c), np.nan)
    for z, p in zip(at, season(F, games)):
        if p is not None: P[z] = p
    return P
