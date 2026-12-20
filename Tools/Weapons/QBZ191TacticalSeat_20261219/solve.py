"""Profile projection against the actual mounted geometry. Every transform maps an existing WPN_root mesh or the new lamp FBX; no scale or mirror tricks."""
import sys, json,numpy as np
from pathlib import Path
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
from common import *
src,w=map(lambda v:Path(v).resolve(),sys.argv[1:3]);base=src.parents[2];old=src.parent/'Inputs'
def depth(v,f,y,z,sign):
    sc=EmbreeScene();mm=TriangleMesh(sc,np.ascontiguousarray(v,'f'),np.ascontiguousarray(f,'i'))
    x=v[:,0].min()-10 if sign==1 else v[:,0].max()+10
    y,z=np.meshgrid(y,z)
    p=np.column_stack([np.full(y.size,x),-y.ravel(),z.ravel()]).astype('f')
    d=np.zeros_like(p);d[:,0]=sign
    dist=sc.run(p,d,query='DISTANCE')
    return np.where((dist>=0)&(dist<500),x+sign*dist,1000.*sign).reshape(y.shape)
def gun(i):
    p,f=raw(source(base,i,1)/'receiver.bin')
    if i:
        d=np.load(w/f'rail{i}.npz');f=np.vstack((f,d['f']+len(p)));p=np.vstack((p,d['p']))
    return p,f
def load(i,s,k):
    if k=='light':
        d=np.load(w/f'lamp{s}.npz')
        return d['p'],d['f']
    return device(old,2,1,k)
def mat(i,s):
    if i==2:return np.array([[0,0,1],[0,1,0],[-1,0,0]],'d')
    return np.diag([1.,1.,1.] if s==1 else [-1.,1.,-1.])
def project(i,s,tag,host):
    p,f=load(i,s,tag)
    q=p[p[:,0]<p[:,0].min()+(.58 if tag=='gold' else .2)]
    sy=340.45 if i==0 else 340.5 if i==1 else 439.
    z0=(63.12 if s==1 else -63.12) if i==0 else ((79.15 if s==1 else -79.15) if i==1 else .688)
    v=host[0]@mat(i,s)
    X=np.arange(sy-73,sy+76,.10);Z=np.arange(z0-24,z0+24,.10)
    guide=depth(v,host[1],X,Z,-1)
    delta=np.array([0.,-sy-.5*(q[:,1].min()+q[:,1].max()),z0-.5*(q[:,2].min()+q[:,2].max())])
    underside=depth(p+delta,f,X,Z,1)
    win=None
    for iz in range(-7,8):
        for iy in range(-20,21,5):
            zz=np.roll(underside,(iz,iy),(0,1))
            gap=zz-guide
            d=-float(gap.min())
            near=gap+d<.04
            n=float(near.sum())*.01
            both=float(min(near[:240].sum(),near[240:].sum()))*.01
            shoulder=float((gap+d<.125).sum())*.01
            score=min(n,133)+min(65,both)*1.3+min(shoulder,180)*.147-abs(iz)*.21-abs(iy)*.12
            if win is None or score>win[0]:win=(score,d,iz,iy,n,both,shoulder)
    _,d,iz,iy,n,both,shoulder=win
    delta+=np.array([d,-iy*.1,iz*.1])
    common=mat(i,s)@delta
    return dict(variant=i,side=s,kind=tag,translate=common.tolist(),area04=round(n,3),both=round(both,3),area125=round(shoulder,3))
if __name__=='__main__':
    solutions=[]
    for i in range(3):
        host=gun(i)
        for s in ([1,2] if i!=2 else [1]):
            for name in types:
                result=project(i,s,name,host);solutions.append(result)
                print(i,s,name,np.round(result['translate'],4),'areas',result['area04'],result['both'],result['area125'],flush=True)
    (w/'estimates.json').write_text(json.dumps(solutions,indent=2))
