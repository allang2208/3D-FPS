"""Convert the live, posed receiver, chassis, and separate foregrips into the R3 emitter frame."""
from pathlib import Path
import sys,json,numpy as np
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
batch,src=[Path(s).resolve() for s in sys.argv[1:3]]
manifest=json.loads((src/'RL01_manifest.json').read_text())
rails=batch/'Rails';jobs=json.loads((rails/'jobs.json').read_text())
def raw(file):
    with file.open('rb') as f:
        n,i=np.fromfile(f,dtype='<i4',count=2)
        v=np.fromfile(f,dtype='<f4',count=n*3).reshape(-1,3)
        t=np.fromfile(f,dtype='<u4',count=i).reshape(-1,3)
        return v,t
def source(key):
    job,side=key.rsplit('_',1);d=jobs[job];definition=d['definition']
    ref='ue_akm / black_falcon_chassis' if definition=='ue_akm' else definition
    part=manifest['runtime_mapping'][ref][int(side)-1]
    detail=manifest['variants'][part]
    return d,part,np.array(detail['canonical_to_blender_mm']),detail['scale']
def inframe(file,T):
    v,f=raw(file)
    v=(v.astype('d')-T[:3,3])@np.linalg.inv(T[:3,:3]).T
    return v,f
def merge(lst):
    vertices=[];faces=[];at=0
    for v,f in lst:
        vertices.append(v);faces.append(f+at);at+=len(v)
    if not faces:return np.empty((0,3)),np.empty((0,3),'i')
    return np.vstack(vertices),np.vstack(faces)
class Ray:
    def __init__(self,v,f):
        self.empty=not len(f)
        if self.empty:return
        self.scene=EmbreeScene();self.geo=TriangleMesh(self.scene,np.ascontiguousarray(v,dtype='f'),np.ascontiguousarray(f,dtype='i'))
    def __call__(self,x,y,start=-32,axis=2,sign=1):
        xx,yy=np.broadcast_arrays(x,y)
        if self.empty:return np.full(xx.shape,1e8)
        s=np.empty((xx.size,3),'f');s[:,axis]=start
        s[:,[i for i in range(3) if i!=axis]]=np.stack([xx.ravel(),yy.ravel()],1)
        direction=np.zeros_like(s);direction[:,axis]=sign
        dist=self.scene.run(s,direction,query='DISTANCE')
        return np.where((dist<0)|(dist>=300),1.e8,start+sign*dist).reshape(xx.shape)
def read_job(key):
    d,part,T,scale=source(key)
    p=rails/key
    materials=(p/'sources.txt').read_text(encoding='utf8').splitlines()
    bore=np.fromstring(materials[2],sep=' ')@np.linalg.inv(T[:3,:3]).T
    body=[inframe(file,T) for file in p.glob('*.bin') if file.name in ('receiver.bin','chassis.bin')]
    grips=[inframe(file,T) for file in p.glob('*.bin') if file.name not in ('receiver.bin','chassis.bin')]
    return d,part,T,scale,bore,merge(body),merge(grips)
if __name__=='__main__':
    for p in sorted(rails.glob('*/sources.txt')):
        k=p.parent.name
        d,part,T,s,bore,body,grips=read_job(k)
        host=Ray(*body);grip=Ray(*grips)
        x=np.arange(-86.,0,.25)*s;y=np.arange(-14,14.1,.35)*s
        vals=host(x[None,:],y[:,None])
        v=grip(x[None,:],y[:,None])
        mid=vals[(np.abs(y)<7),:][:,(x>=-60*s)&(x<=-28*s)]
        probe=np.minimum(host(x[None,:],np.array([-9,0,9])[:,None]*s),99.)
        def metrics(a):return '/'.join(str(round(float(j),1)) for j in np.minimum(np.percentile(a,[0,50]),99))
        print(k,part,'axis',np.round(bore,2),'saddle',metrics(mid),'nearest',metrics(vals),'grip',metrics(v),'seats',np.round(probe[:,::64]).astype(int).tolist(),flush=True)
