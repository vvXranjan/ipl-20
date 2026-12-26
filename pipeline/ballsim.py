"""Ball-level win-probability model.

1. A multinomial logistic model learns what one delivery does (wicket, 0, 1, 2,
   4, 6, or an extra) from wickets down, balls left, scoring environment and,
   when chasing, how the required rate compares with that environment.
2. Dynamic programming plays every remaining ball exactly, so no simulation noise.
3. Four calibration parameters per innings correct what step 2 ignores, mainly that
   balls within an innings are not independent.

Rare match states (nine down, 17 to win) are reached through common ones, which is
why this copes where a classifier trained directly on match results does not.
"""
import numpy as np
from sklearn.linear_model import LogisticRegression

RUNS = [None, 0, 1, 2, 4, 6, 1]          # class 0 = wicket, class 6 = wide or no-ball
SMAX = 320                               # largest score or requirement tracked


def outcome(D):
    c = np.select([D["wk"] > 0, D["wide"] | D["nb"], D["tot"] >= 6, D["tot"] >= 4, D["tot"] >= 2, D["tot"] == 1], [0, 6, 5, 4, 3, 2], 1)
    return c


def design(down, left, env, need=None):
    down, left, env = np.broadcast_arrays(np.asarray(down, float), np.asarray(left, float), np.asarray(env, float))
    t = 1 - left / 120
    cols = [down / 10, (down / 10) ** 2, down >= 7, down >= 9, t, t * t, t ** 6, left > 84, left > 114, env / 160 - 1, down / 10 * t]
    if need is not None:
        r = np.clip(np.asarray(need, float) * 6 / np.maximum(left, 1) / (env / 20), 0, 3)
        cols += [r, r * r, r * t, r * down / 10]
    return np.stack([np.broadcast_to(np.asarray(c, float), down.shape) for c in cols], -1)


def fit(X, c):
    m = LogisticRegression(C=1.0, max_iter=150, tol=1e-3).fit(X, c)
    return np.column_stack([m.intercept_, m.coef_])


TILT = np.array([-1.0, -1, -.5, 0, 1, 1.5, 0])    # direction "bat more freely"


def probs(coef, X, tilt=0.0):
    z = coef[:, 0] + X @ coef[:, 1:].T + tilt * TILT
    e = np.exp(z - z.max(-1, keepdims=True))
    return e / e.sum(-1, keepdims=True)


def expected_total(coef, env, tilt):
    e = np.zeros(11)
    down = 10 - np.arange(1, 11)
    for l in range(1, 121):
        p = probs(coef, design(down, np.full(10, l), env), tilt)
        gain = p @ np.array([0, 0, 1, 2, 4, 6, 1.0])
        e[1:] = (gain + p[:, 0] * e[:-1] + p[:, 1:6].sum(1) * e[1:]) / (1 - p[:, 6])
    return e[10]


def anchor(coef, env):
    """Tilt that makes the simulated average innings equal the scoring environment.
    Without it the model cannot follow seasons that score beyond its training data."""
    lo, hi = -1.0, 1.0
    for _ in range(14):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if expected_total(coef, env, mid) < env else (lo, mid)
    return (lo + hi) / 2


def solve_chase(coef, env, tilt=0.0):
    """V[left, wkts_left, need] = P(chasing side wins). A tie counts as half."""
    n = np.arange(SMAX + 1)
    V = np.zeros((121, 11, SMAX + 1)); V[:, :, 0] = 1;
    V[0, :, 1] = V[:, 0, 1] = 0.5
    down = (10 - np.arange(1, 11))[:, None]
    back = {k: np.maximum(n - k, 0) for k in (1, 2, 4, 6)}
    for l in range(1, 121):
        p = probs(coef, design(down, np.full((10, SMAX + 1), l), env, n[None, :].repeat(10, 0)), tilt)
        prev = V[l - 1]
        fixed = p[..., 0] * prev[:-1] + p[..., 1] * prev[1:] + sum(p[..., i] * prev[1:][:, back[k]] for i, k in ((2, 1), (3, 2), (4, 4), (5, 6)))
        cur = fixed / (1 - p[..., 6])
        for _ in range(6):                       # wides do not use up a ball
            cur = fixed + p[..., 6] * cur[:, back[1]]
            cur[:, 0] = 1
        V[l, 1:] = cur
    return V


def solve_first(coef, env, V, tilt=0.0, chase_balls=120):
    """U[left, wkts_left, score] = P(side batting first wins)."""
    s = np.arange(SMAX + 1)
    end = 1 - V[chase_balls, 10, np.minimum(s + 1, SMAX)]
    U = np.zeros((121, 11, SMAX + 1)); U[0] = end; U[:, 0] = end
    fwd = {k: np.minimum(s + k, SMAX) for k in (1, 2, 4, 6)}
    down = 10 - np.arange(1, 11)
    for l in range(1, 121):
        p = probs(coef, design(down, np.full(10, l), env), tilt)[:, None, :]
        prev = U[l - 1]
        fixed = p[..., 0] * prev[:-1] + p[..., 1] * prev[1:] + sum(p[..., i] * prev[1:][:, fwd[k]] for i, k in ((2, 1), (3, 2), (4, 4), (5, 6)))
        cur = fixed / (1 - p[..., 6])
        for _ in range(6):
            cur = fixed + p[..., 6] * cur[:, fwd[1]]
        U[l, 1:] = cur
    return U


def stack(p, left):
    l = np.log(np.clip(p, .002, .998) / (1 - np.clip(p, .002, .998)))
    return np.column_stack([l, left / 120, l * left / 120])


class BallModel:
    """fit() takes a mask of deliveries; predict() returns P(batting side wins)."""

    def __init__(self, D, env, max_balls, target, usable, second_won, decided, anchored=True):
        self.anchored = anchored
        self.D, self.env, self.usable = D, np.round(env / 3) * 3, usable
        m = D["m"]
        self.left = np.maximum(max_balls[m] - D["b0"], 1)
        self.need = target[m] - D["s0"]
        self.y = np.where(D["inn"] == 1, second_won[m], ~second_won[m]).astype(float)
        self.labelled = decided[m]
        self.c = outcome(D)

    def fit(self, mask):
        D, m, self.coef, self.cal = self.D, self.D["m"], {}, {}
        ok = mask & self.usable[m] & (D["w0"] < 10)
        for i in (0, 1):
            q = ok & (D["inn"] == i) & ((self.need > 0) | (i == 0))
            self.coef[i] = fit(design(D["w0"][q], self.left[q], self.env[m[q]], self.need[q] if i else None), self.c[q])
        raw = self.raw(ok & self.labelled)
        for i in (0, 1):
            q = ok & self.labelled & (D["inn"] == i)
            self.cal[i] = LogisticRegression(C=100.0).fit(stack(raw[q], self.left[q]), self.y[q])
        return self

    def raw(self, mask):
        D, m, P = self.D, self.D["m"], np.full(len(self.left), np.nan)
        for e in np.unique(self.env[m[mask]]):
            k = anchor(self.coef[0], e) if self.anchored else 0.0
            V = solve_chase(self.coef[1], e, k); U = solve_first(self.coef[0], e, V, k)
            here, w = mask & (self.env[m] == e), np.clip(10 - D["w0"], 0, 10)
            for i in (0, 1):
                q = np.where(here & (D["inn"] == i))[0]
                P[q] = V[self.left[q], w[q], np.clip(self.need[q], 0, SMAX)] if i else U[self.left[q], w[q], D["s0"][q]]
        return P

    def predict(self, mask):
        P = self.raw(mask)
        for i in (0, 1):
            q = np.where(mask & (self.D["inn"] == i))[0]
            if len(q): P[q] = self.cal[i].predict_proba(stack(P[q], self.left[q]))[:, 1]
        return P

    def chase_table(self, env, needs=280):
        """Calibrated P(win) by [overs gone, wickets down, runs needed - 1]."""
        V = solve_chase(self.coef[1], env, anchor(self.coef[0], env))
        left = 120 - 6 * np.arange(20)
        T = V[left][:, 10 - np.arange(10), 1:needs + 1]
        L = np.broadcast_to(left[:, None, None], T.shape)
        return self.cal[1].predict_proba(stack(T.ravel(), L.ravel()))[:, 1].reshape(T.shape)
