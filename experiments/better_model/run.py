"""Reproduce ../better-model.md:  .venv/bin/python experiments/better_model/run.py

Takes about an hour on a laptop with eight cores. Finished parts are kept in cache/, so it can be stopped and restarted.
"""
import os; os.environ.setdefault("OMP_NUM_THREADS","1")
import subprocess, sys
from data import *
for f,step in (("r.pkl","ratings.py"),("l.pkl","lineup.py")):
    if not os.path.exists(f"{S}/{f}"): subprocess.run([sys.executable,os.path.join(HERE,step)],check=True)
import engine, train as T
from sklearn.linear_model import LogisticRegression
DESIGN, CHECK = range(2013,2021), range(2021,2027)

def live_season(yr):
    te=(T.S==yr)&T.scored; return yr,T.sim().fit(T.S<yr).predict(te)
def live_all():
    if not os.path.exists(S+"/live.pkl"):
        with engine.mp.get_context("spawn").Pool(5) as p: out=dict(p.map(live_season,[*DESIGN,*CHECK]))
        with open(S+"/live.pkl","wb") as f: pickle.dump(out,f)
    with open(S+"/live.pkl","rb") as f: return pickle.load(f)

def ll(p,t): p=np.clip(p,1e-4,1-1e-4); return -(t*np.log(p)+(1-t)*np.log(1-p))
def ece(p,t): b=np.clip((p*10).astype(int),0,9); return sum(abs(p[b==k].sum()-t[b==k].sum()) for k in range(10))/len(p)
def lv(yrs):
    Q=np.full(len(c),np.nan)
    for yr in yrs: t=scored&(SE==yr); Q[t]=LIVE[yr][t]
    return Q
def show(n,Q,L,yrs):
    t=scored&np.isin(SE,list(yrs))&np.isfinite(Q)&np.isfinite(L); e=ll(Q,y)-ll(L,y); _,g=np.unique(mm[t],return_inverse=True); cn=np.bincount(g); s=np.bincount(g,e[t]); pk=np.random.default_rng(20).integers(0,len(cn),(2000,len(cn))); ci=np.percentile(s[pk].sum(1)/cn[pk].sum(1),[2.5,97.5])
    a,b=t&(inn==0),t&(inn==1); print(f"{n:26} all {ll(Q[t],y[t]).mean():.4f} first {ll(Q[a],y[a]).mean():.4f} chase {ll(Q[b],y[b]).mean():.4f} | vs live {e[t].mean():+.4f} [{ci[0]:+.4f},{ci[1]:+.4f}] | gap {ece(Q[a],y[a])*100:.1f} {ece(Q[b],y[b])*100:.1f} n{len(cn)}")
# team form (Elo, carried 60% between seasons), venue chase record: all before the match
elo=defaultdict(float); lastS={}; form=np.zeros(len(ms)); vch=defaultdict(lambda:[0.,0.]); vb=np.zeros(len(ms)); lg=[10.,20.]; home=np.zeros(len(ms))
import collections; played=defaultdict(collections.Counter)
for k,m in enumerate(ms):
    for t in(m['t1'],m['t2']):
        if lastS.get(t,m['season'])!=m['season']: elo[t]*=.6
        lastS[t]=m['season']
    form[k]=elo[m['t1']]-elo[m['t2']]; w,n=vch[m['venue']]; vb[k]=(w+20*lg[0]/lg[1])/(n+20)-lg[0]/lg[1]
    hs=lambda t:played[t][m['city']]/max(sum(played[t].values()),1); home[k]=(hs(m['t1'])>.3)*1.-(hs(m['t2'])>.3)
    if d['decided'][k]:
        r=1. if m['winner']==m['t1'] else 0.; u=.12*(r-1/(1+np.exp(-form[k]))); elo[m['t1']]+=u; elo[m['t2']]-=u
        vch[m['venue']][0]+=1-r; vch[m['venue']][1]+=1; lg[0]=lg[0]*.99+1-r; lg[1]=lg[1]*.99+1
    for t in(m['t1'],m['t2']): played[t][m['city']]+=1
sgn=np.where(inn==0,1,-1); go=np.where(inn==0,(left+120)/240,left/120)
F={'form':form[mm]*sgn*go,'venue chase':-vb[mm]*sgn*go*4,'home':home[mm]*sgn*go}
def shared(n,extra,yrs,C=100.):
    """home and form get one weight each, used in both innings"""
    A=pickle.load(open(f'{S}/q-{n}.pkl','rb')); Q=np.full(len(c),np.nan)
    for yr in yrs:
        r=A[yr].astype(float); a=scored&(SE<yr)&np.isfinite(r); t=scored&(SE==yr)
        def f(q):
            b=np.column_stack([np.ones(q.sum()),B.stack(r[q],left[q])]); i=inn[q][:,None]
            return np.column_stack([b*(i==0),b*(i==1)]+[F[e][q] for e in extra])
        m=LogisticRegression(C=C,max_iter=800,fit_intercept=False).fit(f(a),y[a]); Q[t]=m.predict_proba(f(t))[:,1]
    shared.last=m.coef_[0]; return Q

ALL=("bat","bowl","ven")
if __name__=="__main__":
    LIVE=live_all()
    for title,yrs,designs in (("Design seasons",DESIGN,(("plain",(),0,0),("pace",(),1,0),("venue",("ven",),1,0),("players",ALL,1,0),("pair",ALL,1,1))),
                              ("Check seasons",CHECK,(("plain",(),0,0),("pace",(),1,0),("venue",("ven",),1,0)))):
        L=lv(yrs); print(title); show("live model",L,L,yrs)
        for n,use,p,pair in designs:
            f=f"{n}-{yrs[0]}"
            if not os.path.exists(f"{S}/q-{f}.pkl"): engine.run(f,use,p,pair,yrs)
            show(n,shared(f,(),yrs),L,yrs); show(n+" + form + home",shared(f,("form","home"),yrs),L,yrs)
