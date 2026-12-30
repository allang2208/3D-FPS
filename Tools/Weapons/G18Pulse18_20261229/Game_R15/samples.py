"""Read hand, weapon and attachment samples from the isolated UE evaluator. Units are cm."""
from pathlib import Path
import sys,os,math,json,functools
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.interpolate import PchipInterpolator as Curve
p=Path(__file__).resolve().parent
project=p.parents[3]
work=project/'Work'/p.parent.name/p.name
art=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/p.parent.name/p.name
review=Path(os.environ.get('FPS_REVIEW_ROOT','F:/FPSGAMEData/ArtReviews'))/'Weapons'/p.parent.name/p.name
sys.path.insert(0,str(work/'deps'))
names=['pulse','g18','n9','viper','de','dw','rsh']
def hom(x):
    x=np.asarray(x)
    m=np.zeros((*x.shape[:-2],4,4))
    m[...,:3,:]=x;m[...,3,3]=1
    return m
def at(x):return x[...,:3,3]
def rot(x):
    q=x[...,:3,:3]
    return q/np.linalg.norm(q,axis=-2,keepdims=True)
def pos(M,v):
    return np.einsum('...ij,...j->...i',M[...,:3,:3],v)+at(M)
def angles(m):
    a=rot(m);delta=a[:-1].swapaxes(-1,-2)@a[1:]
    return np.rad2deg(np.arccos(np.clip((np.trace(delta,axis1=-1,axis2=-2)-1)*.5,-1,1)))
@functools.lru_cache(60)
def geom(file):
    with open(file,'rb') as f:
        n,k=np.fromfile(f,'<i4',2)
        return np.fromfile(f,'<f4',n*3).reshape(n,3).astype(float),np.fromfile(f,'<i4',k).reshape(-1,3)
class Take:
    def __init__(self,k,run='Base'):
        self.name=k;self.path=review/run
        rows=(self.path/(k+'.txt')).read_text(encoding='utf-8-sig').splitlines()
        self.mesh=rows[0]
        self.bones=[];self.parents=[];self.parts=[];extras=[]
        for row in rows[1:]:
            tag,key,*values=row.split()
            if tag=='bone':
                self.bones.append(key.lower());self.parents.append(int(values[0]))
            if tag=='part':self.parts.append((key,*map(int,values)))
            if tag=='add':extras.append(key)
        self.ids={n:i for i,n in enumerate(self.bones)}
        self.parents=np.array(self.parents)
        with open(self.path/(k+'.bin'),'rb') as f:
            n,v,ix,w=map(int,np.fromfile(f,'<i4',4))
            assert n==len(self.bones)
            def fl(z):return np.fromfile(f,'<f4',z).astype(float)
            self.bind=hom(fl(12*n).reshape(n,3,4))
            self.v=fl(3*v).reshape(v,3)
            sk=np.fromfile(f,'<u2',2*v*w).reshape(v,w,2)
            self.j=sk[:,:,0];self.w=sk[:,:,1].astype(float)
            self.w/=np.maximum(1,self.w.sum(1,keepdims=True))
            self.f=np.fromfile(f,'<i4',ix).reshape(-1,3)
            self.extra=dict(zip(extras,hom(fl(12*len(extras)).reshape(-1,3,4))))
            x=fl(-1).reshape(-1,3+(n+4)*12)
        self.t=x[:,0]; self.chamber=x[:,1].astype('f').view('i');self.progress=x[:,2]
        m=hom(x[:,3:].reshape(-1,n+4,3,4))
        self.pose=m[:,:n];self.port,self.dart,self.lid,self.motor=m[:,-4:].transpose(1,0,2,3)
        self.gun=self.b('wpn_root')
        self.side='r' if '_L' in k or '_D1' in k else 'l'
        self.driver=self.j[np.arange(v),self.w.argmax(1)]
        self.mask=np.array([self.bones[j].endswith('_'+self.side) and not self.bones[j].startswith('wpn_') for j in self.driver])
    def b(self,k):return self.pose[:,self.ids[k]]
    def verts(self,frames,ids=None,pose=None):
        if pose is None:pose=self.pose
        m=pose[frames]@self.bind
        if ids is None:ids=slice(None)
        v=self.v[ids]
        out=np.zeros((*m.shape[:-3],len(v),3))
        for j,w in zip(self.j[ids].T,self.w[ids].T):
            mask=w>0
            if not mask.any():break
            out[...,mask,:]+=pos(m[...,j[mask],:,:],v[mask])*w[mask,None]
        return out
    def fingers(self,side=None,hand=False):
        end='_'+(side or self.side)
        digits=('thumb_','index_','middle_','ring_','pinky_')+(('hand_',) if hand else ())
        return np.where([name.endswith(end) and name.startswith(digits) for name in self.bones])[0]
    def fingers_mask(self,side=None,hand=False):return np.flatnonzero(np.isin(self.driver,self.fingers(side,hand)))
    def part(self,name):return geom(self.path/(name+'.geom'))
    def attachments(self):
        for tag,local in self.extra.items():
            v,f=self.part(tag)
            yield tag,pos(local,v),f
if __name__=='__main__':
    for path in sorted((review/sys.argv[1]).glob('*.bin')):
        a=Take(path.stem,sys.argv[1]);i=a.ids['wpn_root']
        print(path.stem,a.mesh.split('/')[-1].split('.')[0],len(a.pose),len(a.bones),len(a.v),'gun',at(a.gun[0]).round(1),'port',at(a.port[0]).round(1),'held',a.side,'seat',a.t[a.chamber==1][:1], 'wrist',at(a.b('hand_'+a.side)[0]).round(1))
