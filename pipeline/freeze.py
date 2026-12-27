"""Freeze the current model before a season starts, so that season can judge it. Run once a year, after train.py:

    .venv/bin/python pipeline/freeze.py 2028

Writes frozen/<season>.json and never overwrites one. The rules are in frozen/README.md.
"""
import datetime, hashlib, json, os, sys
import numpy as np

import load as L, model as M, scorecard, train as T

if __name__ == "__main__":
    year = int(sys.argv[1]); path = os.path.join(scorecard.FOLDER, f"{year}.json")
    if os.path.exists(path): sys.exit(f"{path} exists. A frozen model is never replaced.")
    if T.S.max() >= year: sys.exit(f"The data already has matches from {T.S.max()}. Too late to freeze a model for {year}.")
    D, mm = T.D, T.mm
    sim = T.sim().fit(np.ones(len(mm), bool)); logit, constant = {}, {}
    for i in (0, 1):
        q = (D["inn"] == i) & T.scored; k = mm[q]
        X = M.features(i, D["s0"][q], D["w0"][q], D["b0"][q], T.maxb[k], T.tgt[k], T.env[k], T.par)
        z, m = [s for _, s in M.logit(i).fit(X, T.y_all[q]).steps]
        logit[i] = dict(mean=z.mean_.tolist(), scale=z.scale_.tolist(), coef=m.coef_[0].tolist(), intercept=float(m.intercept_[0]))
        constant[i] = float(T.y_all[q].mean())
    with open(L.ARCHIVE, "rb") as f: data = hashlib.sha256(f.read()).hexdigest()
    F = dict(season=year, frozen=datetime.date.today().isoformat(), through=T.matches[-1]["date"], matches=len(T.matches), data=data,
             ball={i: sim.coef[i].tolist() for i in (0, 1)}, calibration={i: [float(sim.cal[i].intercept_[0])] + sim.cal[i].coef_[0].tolist() for i in (0, 1)},
             logit=logit, constant=constant, par=T.par.tolist())
    F = json.loads(json.dumps(F))
    F["check"] = {k: v.tolist() for k, v in scorecard.odds(F, *scorecard.EXAMPLES).items()}
    os.makedirs(scorecard.FOLDER, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f: json.dump(F, f, indent=0); f.write("\n")
    print(path, scorecard.fingerprint(path))
