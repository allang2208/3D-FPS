"""Measure the moving plate, rather than interpreting a folded side panel as the torso."""
from seat27 import *
def calculate(sex):
    g=sets[1];ref=refs(sex,g)['shirt'];v,a,b=dressed(ref,sex,phase[-1],'waist')
    w=a['w'];thigh=np.array([k['name']in ('thigh_l','thigh_r')for k in b])
    moving=np.bincount(w['v'],weights=w['w']*thigh[w['b']],minlength=len(v))>.98
    tri=torso(v,a,b,ref,'shirt')
    mobile=tri[moving[tri].all(1)]
    assert len(mobile)>200
    keep=tri[~moving[tri].all(1)]
    keep=keep[np.max(abs(a['v'][keep,0]),axis=1)<24.]
    rest=a['v']
    base=radial(v,keep,True)
    otherref=refs(sex,g)['pants'];p,pa,bb=dressed(otherref,sex,phase[-1],'waist')
    t=torso(p,pa,bb,otherref,'pants');t=t[pa['v'][t,2].mean(1)>79]
    base=np.maximum(base,radial(p,t,True))
    refs_=[beltref(read3('After')[1],sex,it,g['pieces'][1]) for it in belts]
    solids=[]
    for ref in refs_:
        u,d,_=dressed(ref,sex,phase[-1],'waist');solids.append(radial(u,d['t'],False))
    for strength in (0.,.12,.22,.3,.38,.46,.54,.62,.7,.8):
        q=v*(1.-strength)+rest*strength
        current=radial(q,mobile,True)
        e=np.maximum(current,base)
        stats=[]
        for band in solids:
            gap=band-e
            stats.append(int(np.sum((band>3)&(gap<-.2)&(zgrid[:,None]>87)&(zgrid[:,None]<112))))
        underside=radial(q,mobile,False)
        visible=(underside>4.)&(base>4.)&(zgrid[:,None]>80.)&(zgrid[:,None]<111)
        low=underside[visible]-base[visible]
        print(sex[0],strength,stats,'leg',np.round(np.percentile(low,[5,50]),1),int((low<-.25).sum()),len(low))
if __name__=='__main__':
    for s in rigs:calculate(s)
