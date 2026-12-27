"""Batter and bowler skill, as it stood before each match, turned into inputs for the odds.

Everything here looks backwards only: the inputs for a match are built before that match is added to the ratings.
The design and the test it has to pass are in docs/experiments/player-skill.md.
"""
from collections import defaultdict
from datetime import date
from math import exp, factorial
import numpy as np

OUT = 6.0                    # runs a dismissal is worth
STAND = 18.0                 # balls a partnership usually lasts
COLS = ("bat", "bowl", "next_bat", "next_bowl")


def _shares():
    """SHARE[left] = share of the remaining balls faced by [each batter at the crease, 1st to come, 2nd, ...]."""
    per = np.zeros((121, 11))
    for t in range(1, 121):
        lam = (t - .5) / STAND
        for k in range(10):
            pr = exp(-lam) * lam ** k / factorial(k)
            per[t, 0] += pr * .5 ** (k + 1)
            for j in range(1, k + 1): per[t, j] += pr * .5 ** (k - j + 1)
    out = np.cumsum(per, 0); out[1:] /= np.arange(1, 121)[:, None]
    return out


SHARE = _shares()


class Ratings:
    def __init__(self, years, pull):
        self.day_fade, self.pull = .5 ** (1 / (365.25 * years)), pull
        self.bat = defaultdict(lambda: [0., 0., 0]); self.bowl = defaultdict(lambda: [0., 0., 0])   # value, balls, day
        self.place = {}                        # usual batting position
        self.load = {}                         # usual balls bowled per match
        self.slot = np.zeros((12, 2))          # value and balls by batting position
        self.usual = np.zeros((2, 20, 5)); self.usual[..., 0] = 1; self.usual[..., 1] = 1.3; self.usual[..., 2] = .05   # balls, bat value parts, bowl value parts
        self.usual[..., 3] = 1.35; self.usual[..., 4] = .045

    def _get(self, table, p, day, prior):
        v, n, d = table.get(p, (0., 0., day)); f = self.day_fade ** (day - d)
        return (v * f + prior * self.pull) / (n * f + self.pull)

    def batter(self, p, pos, day):
        v, n = self.slot[min(pos, 11)]
        return self._get(self.bat, p, day, v / (n + 200))

    def bowler(self, p, day): return self._get(self.bowl, p, day, 0.)

    def _add(self, table, p, day, value, balls):
        r = table[p]; f = self.day_fade ** (day - r[2]) if r[1] else 1.
        r[0], r[1], r[2] = r[0] * f + value, r[1] * f + balls, day


def lineup(R, xi, day):
    """Whole-innings batting and bowling value of a team, from its list and past habits."""
    order = sorted(xi, key=lambda p: R.place.get(p, 9.0))[:11]
    w = SHARE[120]
    bat = sum(w[max(i - 1, 0)] * R.batter(p, i + 1, day) for i, p in enumerate(order))
    return bat, attack(R, xi, {}, day)


def attack(R, xi, bowled, day):
    use = [(R.load.get(p, 0.) * max(24 - bowled.get(p, 0), 0) / 24, p) for p in xi]
    n = sum(u for u, _ in use)
    return sum(u * R.bowler(p, day) for u, p in use) / n if n > 0 else 0.


def inputs(matches, D, max_balls, years, pull):
    """One row per delivery, columns COLS. All zero means average players."""
    X, R = np.zeros((len(D["m"]), 4)), Ratings(years, pull)
    m, inn = D["m"], D["inn"]
    edge = np.searchsorted(m, np.arange(len(matches) + 1))
    legal = ~(D["wide"] | D["nb"])
    for k, M in enumerate(matches):
        day, a, b = date.fromisoformat(M["date"]).toordinal(), edge[k], edge[k + 1]
        xi = [M["players"][M["t1"]], M["players"][M["t2"]]]
        full = [lineup(R, x, day) for x in xi]
        pos, balls = [{}, {}], [defaultdict(int), defaultdict(int)]
        rest = [sorted(x, key=lambda p: R.place.get(p, 9.0)) for x in xi]
        memo_b, memo_a = {}, {}
        for r in range(a, b):                                    # inputs first
            i, s, n, w = inn[r], D["bat"][r], D["non"][r], D["bowl"][r]
            for p in (s, n):
                if p not in pos[i]: pos[i][p] = len(pos[i]) + 1
            left = max(int(max_balls[k]) - int(D["b0"][r]), 1)
            key = (i, s, n, len(pos[i]))
            if key not in memo_b:
                seen = len(pos[i]); come = [p for p in rest[i] if p not in pos[i]][:max(11 - seen, 0)]
                memo_b[key] = np.array([R.batter(s, pos[i][s], day) + R.batter(n, pos[i][n], day)] + [R.batter(p, seen + j + 1, day) for j, p in enumerate(come)])
            v = memo_b[key]; sh = SHARE[min(left, 120)]
            bat = float(v @ sh[:len(v)])
            key = (i, balls[i][w], w, r and D["over"][r])
            if key not in memo_a: memo_a[key] = attack(R, xi[1 - i], balls[i], day)
            here = min(left, 6 - D["b0"][r] % 6)                 # this over belongs to the bowler who has the ball
            bowl = (here * R.bowler(w, day) + (left - here) * memo_a[key]) / left
            if i: scale = left / (left + 6) ** .5; X[r] = bat * scale, bowl * scale, 0, 0
            else:
                n_left = (left + max_balls[k] + 6) ** .5
                X[r] = bat * left / n_left, bowl * left / n_left, full[1][0] * max_balls[k] / n_left, full[0][1] * max_balls[k] / n_left
            balls[i][w] += int(legal[r])
        # then the match is added to the ratings
        q = slice(a, b); i, o = inn[q], np.minimum(D["over"][q], 19); u = R.usual[i, o]
        faced = ~D["wide"][q]; gone = (D["wk"][q] > 0) & (D["out"][q] == D["bat"][q])
        given = D["tot"][q] - D["byes"][q]; took = D["bw"][q].astype(float)
        vb = (D["r"][q] - u[:, 1] / u[:, 0]) - OUT * (gone - u[:, 2] / u[:, 0])
        vw = -(given - u[:, 3] / u[:, 0]) + OUT * (took - u[:, 4] / u[:, 0])
        for table, who, val, ok in ((R.bat, D["bat"][q], vb, faced), (R.bowl, D["bowl"][q], vw, np.ones(b - a, bool))):
            for p in np.unique(who[ok]): z = ok & (who == p); R._add(table, p, day, val[z].sum(), z.sum())
        for j in (0, 1):
            for p, at in pos[j].items():
                z = faced & (i == j) & (D["bat"][q] == p); R.slot[min(at, 11)] += vb[z].sum(), z.sum()
                R.place[p] = .8 * R.place[p] + .2 * at if p in R.place else at
            if (i == j).any():
                for p in xi[1 - j]: R.load[p] = .8 * R.load[p] + .2 * balls[j][p] if p in R.load else balls[j][p]
        R.slot *= .998; R.usual *= .985                          # conditions: roughly the last 60 matches
        np.add.at(R.usual, (i, o), np.column_stack([np.ones(b - a), D["r"][q], gone, given, took]))
    return X
