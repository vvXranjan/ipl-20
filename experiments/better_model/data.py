"""Shared data for the better-model experiment. See ../better-model.md"""
import os, pickle, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
S = os.path.join(HERE, "cache"); os.makedirs(S, exist_ok=True)          # working files, not in git
if not os.path.exists(S + "/d.pkl"):
    import ballsim, train as T
    with open(S + "/d.pkl", "wb") as f:
        pickle.dump(dict(D=T.D, ms=T.matches, env=T.env, maxb=T.maxb, tgt=T.tgt, usable=T.usable, decided=T.decided, second=T.second_won, names=T.names, par=T.par, c=ballsim.outcome(T.D)), f)
import numpy as np, ballsim as B
from datetime import date
from collections import defaultdict
d=pickle.load(open(S+'/d.pkl','rb'))
D,ms,c=d['D'],d['ms'],d['c']; mm,inn,SE=D['m'],D['inn'],D['season']
env=np.round(d['env']/3)*3; left=np.maximum(d['maxb'][mm]-D['b0'],1); need=d['tgt'][mm]-D['s0']
fit_ok=d['usable'][mm]&(D['w0']<10)&((need>0)|(inn==0)); scored=d['decided'][mm]
y=np.where(inn==1,d['second'][mm],~d['second'][mm]).astype(float)
edge=np.searchsorted(mm,np.arange(len(ms)+1)); day=np.array([date.fromisoformat(m['date']).toordinal() for m in ms])
def base(i,q): return B.design(D['w0'][q],left[q],env[mm[q]],need[q] if i else None)
