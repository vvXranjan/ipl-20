"""The exact ball-by-ball calculation, one per match, with optional players, venue and pace of the day."""
from data import *
import multiprocessing as mp
P0,R=pickle.load(open(S+'/r.pkl','rb')); LU=pickle.load(open(S+'/l.pkl','rb'))
KEY={'bat':('bat',4,60),'bowl':('bowl',4,250),'ven':('ven',5,1500)}
G=np.arange(-.3,.31,.15); SM=300; N=np.arange(SM+1)
def crease():
    W=np.zeros((10,11))
    for w in range(10):
        W[w,w+1]=.5; r=.5
        for j in range(w,-1,-1): W[w,j]+=r*(.5 if j else 1); r*=.5
    return W
CR=crease()
def probs(z):
    e=np.exp(z-z.max(-1,keepdims=True)); return e/e.sum(-1,keepdims=True)
def chase(co,e,k,off,lmax=120):
    """V[g,left,wkts,need]; off[wkts-1,7] added to every ball"""
    n=len(G); V=np.zeros((n,lmax+1,11,SM+1),np.float32); V[...,0]=1; V[:,0,:,1]=V[:,:,0,1]=.5
    down=(10-np.arange(1,11))[:,None]; bk={r:np.maximum(N-r,0) for r in(1,2,4,6)}; tl=((k+G)[:,None]*B.TILT)[:,None,None]
    for l in range(1,lmax+1):
        z=co[:,0]+B.design(down,np.full((10,SM+1),l),e,N[None].repeat(10,0))@co[:,1:B0[1]].T+off[:,None,:]
        p=probs((z[None]+tl).astype(np.float32)); pv=V[:,l-1]
        fx=p[...,0]*pv[:,:-1]+p[...,1]*pv[:,1:]
        for i,r in((2,1),(3,2),(4,4),(5,6)): fx=fx+p[...,i]*pv[:,1:][...,bk[r]]
        cu=fx/(1-p[...,6])
        for _ in range(4): cu=fx+p[...,6]*cu[...,bk[1]]; cu[...,0]=1
        V[:,l,1:]=cu
    return V
def first(co,e,k,off,end):
    n=len(G); U=np.zeros((n,121,11,SM+1),np.float32); U[:,0]=end[:,None]; U[:,:,0]=end[:,None]
    fw={r:np.minimum(N+r,SM) for r in(1,2,4,6)}; down=10-np.arange(1,11); tl=((k+G)[:,None]*B.TILT)[:,None]
    for l in range(1,121):
        z=co[:,0]+B.design(down,np.full(10,l),e)@co[:,1:B0[0]].T+off; p=probs(z[None]+tl).astype(np.float32)[:,:,None]; pv=U[:,l-1]
        fx=p[...,0]*pv[:,:-1]+p[...,1]*pv[:,1:]
        for i,r in((2,1),(3,2),(4,4),(5,6)): fx=fx+p[...,i]*pv[:,1:][...,fw[r]]
        cu=fx/(1-p[...,6])
        for _ in range(4): cu=fx+p[...,6]*cu[...,fw[1]]
        U[:,l,1:]=cu
    return U
def stand(i,co,e,k,o,V,wk,L):
    """W[g,left,x] with wk wickets in hand and offsets o for this pair; after a wicket, the pre-match table V"""
    n=len(G); W=np.zeros((n,L+1,SM+1),np.float32); W[:,0]=V[:,0,wk]; tl=((k+G)[:,None]*B.TILT)[:,None]
    ix={r:(np.maximum(N-r,0) if i else np.minimum(N+r,SM)) for r in(1,2,4,6)}
    for l in range(1,L+1):
        X=B.design(np.full(SM+1,10-wk),np.full(SM+1,l),e,N) if i else B.design(np.array([10-wk]),np.array([l]),e)
        p=probs((co[:,0]+X@co[:,1:B0[i]].T+o)[None]+tl).astype(np.float32); pv=W[:,l-1]
        fx=p[...,0]*V[:,l-1,wk-1]+p[...,1]*pv
        for j,r in((2,1),(3,2),(4,4),(5,6)): fx=fx+p[...,j]*pv[...,ix[r]]
        cu=fx/(1-p[...,6])
        for _ in range(4):
            cu=fx+p[...,6]*cu[...,ix[1]]
            if i: cu[...,0]=1
        W[:,l]=cu
    return W
B0=(12,16)                                   # base columns incl. intercept, first innings / chase
def feats(i,q,use): return np.column_stack([base(i,q)]+[R[KEY[n]][q] for n in('bat','bowl','ven') if n in use]).astype(float)
def fit(i,q,use,w=None):
    # natural units on purpose: it keeps the scoring-level effect near zero, so new scoring levels are handled by the anchor
    from sklearn.linear_model import LogisticRegression
    m=LogisticRegression(C=1.,max_iter=150,tol=1e-3).fit(feats(i,q,use),c[q],sample_weight=w); return np.column_stack([m.intercept_,m.coef_])
def gauss(m,s): p=np.exp(-.5*((G[:,None]-np.atleast_1d(m)[None])/max(s,1e-3))**2)+1e-300; return p/p.sum(0)
def ball_ll(co,i,q,use,k): 
    z=co[:,0]+feats(i,q,use)@co[:,1:].T; o=np.empty((len(q),len(G)))
    for j,g in enumerate(G): p=probs(z+(k[mm[q]]+g)[:,None]*B.TILT); o[:,j]=np.log(p[np.arange(len(q)),c[q]])
    return o
def pace(ll1,ll2):
    """max marginal likelihood for spread s and carry-over r"""
    best=None
    for s in(.02,.06,.1,.14,.18,.22,.28):
        p1=gauss(0,s)[:,0]; a=np.exp(ll1-ll1.max(1,keepdims=True))*p1
        for r in(0,.3,.5,.7,.9):
            T=gauss(r*G,s*(1-r*r)**.5)      # [g2,g1]
            v=(np.log(((a@T.T)*np.exp(ll2-ll2.max(1,keepdims=True))).sum(1))).sum()
            if best is None or v>best[0]: best=(v,s,r)
    return best[1:]
def season(a):
    yr,use,usepace,pair=a; tr=fit_ok&(SE<yr); co=[fit(i,np.where(tr&(inn==i))[0],use) for i in(0,1)]
    bc=[co[0][:,:12],co[1][:,:16]]; es=np.unique(env); an={e:B.anchor(bc[0],e) for e in np.unique(env[(np.array([m['season'] for m in ms])<=yr)])}; k=np.array([an.get(e,0.) for e in env])
    s,r=.001,0.
    if usepace:
        ll=[]; both=np.array([d['usable'][j] and ms[j]['season']<yr for j in range(len(ms))]); 
        for i in(0,1):
            q=np.where(tr&(inn==i)&both[mm])[0]; o=ball_ll(co[i],i,q,use,k); t=np.zeros((len(ms),len(G))); np.add.at(t,mm[q],o); ll.append(t[both])
        s,r=pace(*ll)
    P=np.full(len(c),np.nan); 
    def off(i,j):
        m=LU[j][i]; o=np.zeros((10,7)); at=B0[i]; 
        for n in('bat','bowl','ven'):
            if n not in use: continue
            A=co[i][:,at:at+7]; at+=7
            if n=='bat': v=CR[(10-np.arange(1,11))][:,:len(m['bat'])]@m['bat']
            elif n=='bowl': v=np.repeat((m['load']/m['load'].sum()@m['bowl'])[None],10,0)
            else: v=np.repeat(R[KEY['ven']][edge[j]][None],10,0)
            o+=v@A.T
        return o
    p1=gauss(0,s)[:,0]; T=gauss(r*G,s*(1-r*r)**.5 if usepace else .001)
    for j in range(len(ms)):
        if ms[j]['season']>yr or not d['decided'][j]: continue
        V=chase(co[1],env[j],k[j],off(1,j)); q=np.arange(edge[j],edge[j+1]); q1,q2=q[inn[q]==0],q[inn[q]==1]
        end=1-np.einsum('hg,hn->gn',T,V[:,d['maxb'][j],10][:,np.minimum(N+1,SM)]); U=first(co[0],env[j],k[j],off(0,j),end)
        def dyn(i,q,T0):
            val=np.zeros((len(q),len(G))); m=LU[j][i]; wkq=np.clip(10-D['w0'][q],0,10); x=np.clip(need[q],0,SM) if i else np.minimum(D['s0'][q],SM)
            rb=dict(zip(m['order'],m['bat'])); used=defaultdict(int); at={n:B0[i]+7*z for z,n in enumerate([n for n in('bat','bowl','ven') if n in use])}
            cut=[0]+[z for z in range(1,len(q)) if D['w0'][q[z]]!=D['w0'][q[z-1]] or D['over'][q[z]]//4!=D['over'][q[z-1]]//4]+[len(q)]
            for a,b in zip(cut[:-1],cut[1:]):
                w=int(wkq[a])
                if w<1: val[a:b]=T0[:,left[q[a:b]],wkq[a:b],x[a:b]].T; continue
                o=np.zeros(7)
                if 'bat' in use: o+=(rb.get(D['bat'][q[a]],np.zeros(7))+rb.get(D['non'][q[a]],np.zeros(7)))/2@co[i][:,at['bat']:at['bat']+7].T
                if 'bowl' in use:
                    h=np.array([l*max(24-used[p],0)/24 for p,l in zip(m['bowlers'],m['load'])]); h=h if h.sum()>0 else m['load']
                    o+=(h/h.sum()@m['bowl'])@co[i][:,at['bowl']:at['bowl']+7].T
                if 'ven' in use: o+=R[KEY['ven']][edge[j]]@co[i][:,at['ven']:at['ven']+7].T
                W=stand(i,co[i],env[j],k[j],o,T0,w,int(left[q[a]])); val[a:b]=W[:,left[q[a:b]],x[a:b]].T
                for z in range(a,b): used[D['bowl'][q[z]]]+=not(D['wide'][q[z]] or D['nb'][q[z]])
            return val
        def run(i,q,pr,val):
            ll=ball_ll(co[i],i,q,use,k); cum=np.vstack([np.zeros(len(G)),np.cumsum(ll,0)]); w=np.exp(cum-cum.max(1,keepdims=True))*pr; w/=w.sum(1,keepdims=True)
            P[q]=(w[:-1]*val).sum(1); return w[-1]
        wk=np.clip(10-D['w0'][q1],0,10); post=run(0,q1,p1,dyn(0,q1,U) if pair else U[:,left[q1],wk,np.minimum(D['s0'][q1],SM)].T)
        wk=np.clip(10-D['w0'][q2],0,10); run(1,q2,T@post,dyn(1,q2,V) if pair else V[:,left[q2],wk,np.clip(need[q2],0,SM)].T)
    return yr,P.astype(np.float32),(s,r)
def run(name,use,usepace,pair,yrs):
    """Forecast each season, and every season before it, with a model fitted on the seasons before it."""
    with mp.get_context('fork').Pool(6) as p: res=p.map(season,[(yr,use,usepace,pair) for yr in yrs][::-1],chunksize=1)
    with open(f'{S}/q-{name}.pkl','wb') as f: pickle.dump({a:b for a,b,_ in res},f)
