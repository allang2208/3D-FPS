"""Resolve visible and hidden layers on exact recorded camera rays."""
from fit_scan import *
import numpy as np
pb0,m0,items=read3('After')
def refs(sex,g):
    m=rigged(m0,sex);b=rigged(pb0,sex);h,s,p,a,f=g['pieces'];gl=m['items'][a];q=m['items'][s];layer=q.get('underlayer_meshes',{})
    selected=outfit(m,b,sex,g)
    base=gl.get('skin_meshes',{}).get(sex)or m['profiles'][b['body_mesh']]['native_bare_skin']
    selected['base']=base
    return {k:layer.get(v,v)if k in ('base','pants','boots')else v for k,v in selected.items()if k in ('base','pants','shirt','gloves','boots','owner')}
def ray(camera,u,v):
    eye=np.asarray(camera['eye']);aim=np.asarray(camera['aim']);at=norm(aim-eye)
    right=norm(np.cross([0,0,1.],at));up=np.cross(at,right)
    scale=np.tan(np.deg2rad(camera['fov']*.5))/540.
    return eye,norm(at+scale*((u-540.)*right+(432.-v)*up))
def hits(eye,dir,p,t):
    a,b,c=p[t].transpose(1,0,2);x=b-a;y=c-a
    n=np.cross(x,y);den=n@dir
    behind=eye-a
    h=np.cross(behind,dir)
    det=np.where(abs(den)>1.e-13,den,np.nan)
    u=-np.sum(h*y,1)/det;v=np.sum(h*x,1)/det
    d=-np.sum(behind*n,1)/det
    rows=np.flatnonzero((d>=0)&(u>=0)&(v>=0)&(u+v<=1.))
    return [(int(j),float(d[j]),np.round(eye+d[j]*dir,2).tolist(),round(float(norm(n[j])@dir),4))for j in rows[np.argsort(d[rows])]]
def trace(sex,g,slot,px):
    cs=read(art/'After/Studio/cameras.json')
    label=g['id']+'_'+sex+'_'+slot
    for part,ref in refs(sex,g).items():
        if part in ('owner','boots','gloves'):continue
        pose='Crouch.Idle'if label.endswith('_C')else 'Rifle.Idle'
        v,a,b=dressed(ref,sex,pose,'waist')
        _,hip,_=poses(sex,pose)
        p=transform(v,hip)
        for u,y in px:
            data=hits(*ray(cs[label],u,y),p,a['t'])
            print(part,u,y,[(int(slots(a)[j]),j,round(d,3),loc,sign)for j,d,loc,sign in data[:5]])
if __name__=='__main__':trace('Kaitlin',sets[7],belts[0]+'_A',[(667,733),(650,730),(470,609)])
