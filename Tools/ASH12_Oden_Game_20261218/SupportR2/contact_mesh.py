"""Skin the game's actual hand vertices against the mounted 3D hardware for intersection checks."""
from evaluate import *
from collections import defaultdict
def export():
    dest=W/'Contact';dest.mkdir(exist_ok=True)
    for v in variants:
        names,lo,raw=load(v)
        g,ix=rig(v,'idle')
        basis=m.inv(g[0,ix['WPN_root']])@rail(g[:1],ix)[0]
        for f,grip in enumerate(families):
            frame=lo['idle']
            streams={}
            mount=triangles(v,grip)
            mount=mount[(mount[:,:,1].min(1)<=44.)&(mount[:,:,1].max(1)>=16.)]
            streams['hardware']=mount
            data=raw[frame,f,8:36].astype('d')
            a=mats(data)
            rigPose=m.inv(basis)@m.inv(a[-1])@a[:-1]
            for kind in ('skin','gloves'):
                p,w,bind,t,ma=meshdata(kind)
                valid=(w[:,[H]+F].sum(1)>.45)
                t=t[valid[t].all(1)]
                weights=w/w.sum(1,keepdims=True).clip(min=1.e-7)
                mx=(weights[:,:27]@((rigPose@m.inv(bind[:27]))[:,:3].reshape(-1,12))).reshape(-1,3,4)
                points=m.mv(mx[:,:,:3],p)+mx[:,:,3]
                streams[kind]=points[t].astype('f')
                streams[kind+'_labels']=w[t].mean(1).argmax(1)
            np.savez(dest/f'{v}_{grip}.npz',**streams)
    (dest/'names.json').write_text(json.dumps(m.bones),'utf8')
if __name__=='__main__':export()
