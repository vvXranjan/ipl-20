"""Grade each frozen model on the season it was frozen for. The rules are in frozen/README.md."""
import glob, hashlib, json, os
import numpy as np
import ballsim as B, challenger as H, load as L, model as M

FOLDER = os.path.join(L.ROOT, "frozen")
MODELS = os.path.join(FOLDER, "[0-9][0-9][0-9][0-9].json")      # each may have a challenger beside it: <season>-challenger.json
ENOUGH = 10            # graded matches before an interval means anything
# Made-up situations whose odds are stored with the model, so a later change to the code cannot quietly change its answers.
# innings, score, wickets, balls gone, balls allowed, target, average innings
EXAMPLES = [np.array(c) for c in zip((0, 0, 0, 0, 120, 0, 198.85), (0, 55, 1, 36, 120, 0, 198.85), (0, 170, 6, 108, 120, 0, 204.), (0, 90, 8, 100, 120, 0, 171.),
                                     (1, 0, 0, 0, 120, 200, 198.85), (1, 100, 3, 60, 120, 200, 198.85), (1, 150, 9, 90, 120, 167, 187.), (1, 190, 5, 118, 120, 196, 210.))]


def fingerprint(path):
    with open(path, "rb") as f: return hashlib.sha256(f.read()).hexdigest()


def odds(F, inn, s0, w0, b0, max_balls, target, env):
    """P(batting side wins) before each ball, from the frozen numbers alone."""
    inn, n = np.asarray(inn), len(inn)
    m = B.BallModel.__new__(B.BallModel)
    m.anchored, m.D, m.env = True, dict(m=np.arange(n), inn=inn, s0=s0, w0=w0), np.round(env / 3) * 3
    m.left, m.need = np.maximum(max_balls - b0, 1).astype(int), (target - s0).astype(int)
    m.D.update(s0=np.asarray(s0, int), w0=np.asarray(w0, int)); m.coef = {i: np.array(F["ball"][str(i)]) for i in (0, 1)}
    raw, out = m.raw(np.ones(n, bool)), {k: np.zeros(n) for k in ("sim", "logit", "constant")}
    squash = lambda z: 1 / (1 + np.exp(-z))
    for i in (0, 1):
        q = inn == i
        if not q.any(): continue
        c, g = np.array(F["calibration"][str(i)]), F["logit"][str(i)]
        out["sim"][q] = squash(c[0] + B.stack(raw[q], m.left[q]) @ c[1:])
        X = M.features(i, s0[q], w0[q], b0[q], max_balls[q], target[q], env[q], np.array(F["par"]))
        out["logit"][q] = squash(g["intercept"] + (X - g["mean"]) / g["scale"] @ np.array(g["coef"]))
        out["constant"][q] = F["constant"][str(i)]
    return out


def grade(path, C, done):
    with open(path, encoding="utf-8") as f: F = json.load(f)
    D, matches, code, year = C["D"], C["matches"], C["teams"][0], F["season"]
    card = dict(y=year, frozen=F["frozen"], through=F["through"], learned=F["matches"], id=fingerprint(path), done=year in done,
                played=sum(m["season"] == year for m in matches), graded=0, rows=[])
    rival = path[:-5] + "-challenger.json"
    if os.path.exists(rival):
        with open(rival, encoding="utf-8") as f: R = json.load(f)
        card["rival"] = dict(frozen=R["frozen"], through=R["through"], learned=R["matches"], id=fingerprint(rival))
    ok = np.array([C["usable"][k] and m["season"] == year and m["winner"] is not None for k, m in enumerate(matches)])
    r = np.where(ok[D["m"]])[0]
    if not len(r): return card
    k, inn = D["m"][r], D["inn"][r]
    col = lambda f: np.array([f(m) for m in matches])[k]
    P = odds(F, inn, D["s0"][r], D["w0"][r], D["b0"][r], col(lambda m: m["max_balls"]), col(lambda m: m["target"] or 0), C["env"][k])
    if "rival" in card: P["rival"] = H.grade(H.unpack(R), C, year)[r]
    second = col(lambda m: m["winner"] == m["t2"]); y = np.where(inn == 1, second, ~second).astype(float)
    loss = {n: M.logloss(y, p) for n, p in P.items()}
    card["score"] = {n: dict(all=float(loss[n].mean()), first=float(loss[n][inn == 0].mean()), chase=float(loss[n][inn == 1].mean())) for n in P}
    ids, g = np.unique(k, return_inverse=True); n = np.bincount(g); card["graded"] = len(ids)
    if len(ids) >= ENOUGH:                                   # resample whole matches
        pick = np.random.default_rng(20).integers(0, len(n), (2000, len(n)))
        def interval(a, b): t = np.bincount(g, loss[a] - loss[b]); return [float(x) for x in np.percentile(t[pick].sum(1) / n[pick].sum(1), [2.5, 97.5])]
        card["lead"] = interval("sim", "logit")
        if "rival" in card: card["rival"]["lead"] = interval("rival", "sim")
    each = {m: np.bincount(g, v) / n for m, v in loss.items()}
    for j, i in enumerate(ids):
        m = matches[i]; brk = np.where((k == i) & (inn == 1))[0][0]; p = P["sim"][brk]
        card["rows"].append([m["id"], m["date"], code[m["t1"]], code[m["t2"]], code[m["winner"]], round(float(p if m["winner"] == m["t2"] else 1 - p), 3),
                             int(n[j]), round(float(each["sim"][j]), 4), round(float(each["logit"][j]), 4)] + ([round(float(each["rival"][j]), 4)] if "rival" in each else []))
    return card


def cards(C, done): return [grade(p, C, done) for p in sorted(glob.glob(MODELS), reverse=True)]
