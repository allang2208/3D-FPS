"""Selective V9 elbow and knuckle relaxation on remaining triangle contacts."""
from relax6 import *
def polish(label,new):
    d=np.load(work/(label+'.npz'));p,m,b=d['p'],d['m'],d['bones']
    data=np.load(work/(label+'_pairs.npz'));flags=data['mask']
    orig=p.copy()
    selfhit=(flags&2)>0
    affected=band(spread_mask(selfhit,13,8.),3,1.32)
    for i in np.flatnonzero(affected.max(1)>.0005):
        strength=affected[i,:,None]
        for _ in range(31):p[i]+=.64*strength*(W@p[i]-p[i])
    # Keep hard-surface corners from threading the web of the hand.
    pad=band(((flags&32).max(1)>0).astype('f'),5,1.26)
    for i in np.flatnonzero(pad>.001):
        q=xform(p[i],inv(m[i,3]));x,y,z=q.T
        amp=np.exp(-((x+1.2)/1.2)**2-((y-2.34)/1.28)**2-((z-.18)/1.5)**2)
        p[i]+=np.outer(amp*pad[i]*(~right),m[i,3,:3,:3]@np.array([-.33,.65,-.09]))
    ids=np.flatnonzero(norm(p-orig).max(1)>1.e-6)
    sub=p[ids]
    project(sub,m[ids],.043,(0,3,4),5)
    envelope(sub,m[ids],(0,3,4),.069)
    p[ids]=sub
    save(new,p,m,b)
    print(len(ids),'contact adjustments',flush=True)
if __name__=='__main__':polish(*sys.argv[1:3])
