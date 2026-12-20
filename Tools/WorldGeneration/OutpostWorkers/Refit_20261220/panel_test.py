from contacts import *
def zone(w):
 wt=w.v[w.tri].mean(1);ap=(w.mt==2)&(wt[:,2]<103)
 return edges(w.tri[ap]),Tree(w.v,w.tri[(w.mt==1)&(wt[:,2]<107)&(wt[:,2]>34)])
def diag(w):
 e,t=zone(w)
 for k,f in [('DriveWagon',0),('Walk',6),('Walk',30),('BoardWagonL',72),('SitTavern',54)]:
    m=clip(k)[f];v=w.skin(m)
    t.refit(v);h,_=t.check(v,e)
    if not len(h):print(k,'clear');continue
    print(k,len(h),'rest',np.array([w.v[e[h,0]].min(0),w.v[e[h,0]].max(0)]).round(1).ravel(),'posed',np.array([v[e[h,0]].min(0),v[e[h,0]].max(0)]).round(1).ravel())
if __name__=='__main__':diag(mesh("Worker_2"))
