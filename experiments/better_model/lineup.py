"""Expected batting order and attack for each match, from the team list and past habits."""
from data import *
P,R=pickle.load(open(S+'/r.pkl','rb'))
def table(who,years,pull):
    """rating of every listed player as of each match"""
    O=defaultdict(lambda:np.zeros(7));E=defaultdict(lambda:np.zeros(7));last={};lam=np.log(2)/(365.25*years);share=np.bincount(c,minlength=7)/len(c);usual=np.ones((2,7))*1000*share;Y=np.eye(7)[c];out=[]
    for k,M in enumerate(ms):
        a,b=edge[k],edge[k+1];drift=usual[0]/usual[1];r={}
        for t in(M['t1'],M['t2']):
            for p in M['players'][t]:
                f=np.exp(-lam*(day[k]-last[p])) if p in last else 1.; r[p]=np.log((O[p]*f+pull*share)/(E[p]*f+pull*share))
        out.append(r)
        for p in np.unique(who[a:b]):
            z=np.where(who[a:b]==p)[0]+a; f=np.exp(-lam*(day[k]-last[p])) if p in last else 1.
            O[p]=O[p]*f+Y[z].sum(0);E[p]=E[p]*f+(P[z]*drift).sum(0);last[p]=day[k]
        usual*=.985;usual[0]+=Y[a:b].sum(0);usual[1]+=P[a:b].sum(0)
    return out
bat,bowl=table(D['bat'],4,60),table(D['bowl'],4,250)
place,load={},{}; L=[]
for k,M in enumerate(ms):
    xi=[M['players'][M['t1']],M['players'][M['t2']]]; rec=[]
    for i in(0,1):                       # innings i: batting side xi[i], bowling side xi[1-i]
        order=sorted(xi[i],key=lambda p:place.get(p,9.))[:11]; w=np.array([load.get(p,0.) for p in xi[1-i]])
        if w.sum()==0: w=w+1
        rec.append(dict(order=order,bat=np.array([bat[k][p] for p in order]),bowlers=list(xi[1-i]),bowl=np.array([bowl[k][p] for p in xi[1-i]]),load=w))
    L.append(rec)
    a,b=edge[k],edge[k+1]
    for i in(0,1):
        z=np.where(inn[a:b]==i)[0]+a
        if not len(z): continue
        pos={}
        for r in z:
            for p in(D['bat'][r],D['non'][r]): pos.setdefault(p,len(pos)+1)
        for p,at in pos.items(): place[p]=.8*place[p]+.2*at if p in place else at
        cnt=defaultdict(int)
        for r in z: cnt[D['bowl'][r]]+=1
        for p in xi[1-i]: load[p]=.8*load[p]+.2*cnt[p] if p in load else cnt[p]
pickle.dump(L,open(S+'/l.pkl','wb')); print(len(L),L[-1][0]['order'][:3],[d['names'][p] for p in L[-1][0]['order']])
