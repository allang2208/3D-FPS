"""Quantify imported UE skin against its authored single-pistol rig in cm."""
import sys,os,json
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
import numpy as np
from numba import njit
import cv2
tool=Path(__file__).resolve().parent;proj=tool.parents[1];job=proj/'Work'/tool.name
def matrix(b):
    a=np.array(b);m=np.tile(np.eye(4),(len(b),1,1));m[:,:3,3]=a[:,:3]
    m[:,:3,:3]=Rotation.from_quat(a[:,3:7]).as_matrix()*a[:,None,7:]
    return m
def trans(m,v):return (m[...,:3,:3]@v[...,None])[...,0]+m[...,:3,3]
class Model:
    def __init__(self,key,phase='Baseline'):
        folder=job/phase
        data=json.loads((folder/(key+'.json')).read_text())
        self.clips=json.loads((folder/(key+'_motion.json')).read_text()) if (folder/(key+'_motion.json')).exists() else {}
        self.names=data['names'];self.id=self.names.index
        self.v=np.array(data['v']);self.f=np.array(data['f'],int);self.ids=np.array(data['ids'])
        self.ref=matrix(data['ref']);self.ri=np.linalg.inv(self.ref);self.slots=data['slots']
        self.w=np.zeros((len(self.v),len(self.names)))
        for i,ws in enumerate(data['w']):
            for j,val in ws:self.w[i,j]=val
        self.tags=np.array([self.names[j] for j in np.argmax(self.w,1)])
        self.arm=np.unique(self.f[self.ids<3]);self.gun=np.unique(self.f[(self.ids>=3)&(self.ids!=self.slots.index('M_N9_ReserveMagazine') if 'M_N9_ReserveMagazine' in self.slots else True)])
        self.key=key;self.rows,self.bones=np.nonzero(self.w);self.weight=self.w[self.rows,self.bones,None]
        self.dominant='l' if key.endswith('L') else 'r'
    def skin(self,role='idle',idx=0):
        p=self.clips[role][idx]
        b=matrix(p['b']);m=b@self.ri
        v=self.v.copy()
        a=trans(m[self.bones],v[self.rows])*self.weight
        coords=np.zeros_like(v);np.add.at(coords,self.rows,a)
        return coords,b
@njit(cache=True)
def draw(p,f,colors,w,h):
    img=np.full((h,w,3),35,np.uint8);z=np.full((h,w),1e7)
    for k in range(len(f)):
        i,j,l=f[k]
        a,b,c=p[i];d,e,g=p[j];m,n,q=p[l]
        dx=d-a;dy=e-b;dz=g-c;ux=m-a;uy=n-b;uz=q-c
        det=dx*uy-ux*dy
        if abs(det)<1e-6:continue
        nx=dy*uz-uy*dz;ny=dz*ux-uz*dx;nz=det
        shade=.47+.62*abs(.32*nx+.7*ny+.64*nz)/(nx*nx+ny*ny+nz*nz)**.5
        for y in range(max(0,int(min(b,e,n))),min(h,int(max(b,e,n))+1)):
            for x in range(max(0,int(min(a,d,m))),min(w,int(max(a,d,m))+1)):
                alpha=((x-a)*uy-(y-b)*ux)/det;beta=((y-b)*dx-(x-a)*dy)/det
                if alpha<0 or beta<0 or alpha+beta>1:continue
                dep=c+dz*alpha+uz*beta
                if dep<z[y,x]:
                    z[y,x]=dep
                    for u in range(3):img[y,x,u]=min(255.,shade*colors[k,u])
    return img
def fig(d,v,b,side=0,w=476,h=345):
    pivot=b[d.id('WPN_Trigger'),:3,3]
    R=np.array([[1,0,0],[0,0,1],[0,1,0]]) if not side else np.array([[0,side,0],[0,0,1],[side,0,0]])
    p=(v-pivot)@R.T;p[:,:2]*=[-12.,-12.];p[:,:2]+=[w*.5,h*.43]
    colors=np.array([[216,158,127] if m<3 else [138,158,201] if 'magazine' not in d.slots[m].lower() else [210,190,93] for m in range(len(d.slots))],float)
    return draw(p,d.f,colors[d.ids],w,h)
if __name__=='__main__':
    phase=sys.argv[1] if len(sys.argv)>1 else 'Baseline'
    images=[]
    for key in ['N','V','NL','VL']:
        d=Model(key,phase);v,b=d.skin()
        images.append(np.hstack([fig(d,v,b,i) for i in [0,1,-1]]))
        kd=cKDTree(v[d.gun])
        for side in 'rl':
            dist=kd.query(v)[0]
            print(key,side,[(tag,round(float(np.percentile(dist[np.char.startswith(d.tags,tag)&np.char.endswith(d.tags,'_'+side)],5)),2)) for tag in ('hand','thumb','index','middle','ring','pinky')])
    cv2.imwrite(str(job/phase/'pose.png'),np.vstack(images)[:,:,::-1])
