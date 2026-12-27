"""How often each outcome happened with this batter, bowler or venue against what was expected, using earlier matches only."""
from data import *
def expected():
    P=np.zeros((len(c),7))
    for yr in np.unique(SE):
        tr=fit_ok&((SE<yr) if yr>2009 else (SE<=2009))
        for i in(0,1):
            q=np.where((SE==yr)&(inn==i))[0]; a=np.where(tr&(inn==i))[0]
            P[q]=B.probs(B.fit(base(i,a),c[a]),base(i,q))
    return P
def rate(P,who,years,pull):
    out=np.zeros((len(c),7)); O=defaultdict(lambda:np.zeros(7)); E=defaultdict(lambda:np.zeros(7)); last={}
    lam=np.log(2)/(365.25*years); share=np.bincount(c,minlength=7)/len(c); usual=np.ones((2,7))*1000*share
    Y=np.eye(7)[c]; memo={}
    for k in range(len(ms)):
        a,b=edge[k],edge[k+1]; drift=usual[0]/usual[1]             # league-wide change since the model was fitted
        keys,g=np.unique(who[a:b],return_inverse=True)
        for j,p in enumerate(keys):
            f=np.exp(-lam*(day[k]-last[p])) if p in last else 1.; O[p]*=f; E[p]*=f; last[p]=day[k]
            z=np.where(g==j)[0]+a
            out[z]=np.log((O[p]+pull*share)/(E[p]+pull*share)); O[p]+=Y[z].sum(0); E[p]+=(P[z]*drift).sum(0)
        usual*=.985; usual[0]+=Y[a:b].sum(0); usual[1]+=P[a:b].sum(0)
    return out
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    P=expected(); print('expected done',flush=True); ven=np.array([m['venue'] for m in ms])[mm]
    jobs={(n,h,p):(w,h,p) for n,w,hs,ps in(('bat',D['bat'],(2,4),(60,150)),('bowl',D['bowl'],(2,4),(100,250)),('ven',ven,(2,5),(500,1500))) for h in hs for p in ps}
    import multiprocessing as mp
    with ProcessPoolExecutor(5,mp_context=mp.get_context('fork')) as ex: R={k:f.result().astype(np.float32) for k,f in {k:ex.submit(rate,P,*v) for k,v in jobs.items()}.items()}
    pickle.dump((P,R),open(S+'/r.pkl','wb')); print({k:v.std(0).round(2).tolist() for k,v in list(R.items())[:9:4]})
