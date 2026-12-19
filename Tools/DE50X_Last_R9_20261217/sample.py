"""Decode the supplied GMA into the three selected source takes in local space."""
from pathlib import Path
import sys,os,json,runpy,hashlib
os.environ['OPENBLAS_NUM_THREADS']='2'
os.environ['OMP_NUM_THREADS']='4'
import numpy as np
from scipy.spatial.transform import Rotation
here=Path(__file__).resolve().parent
base=here.parents[1];work=base/'Work'/here.name
prev=here.parent/'DE50X_Retarget_R6_20261217'
r6=work.parent/prev.name
sys.path.extend([str(prev),str(here.parent/'DE50XCompare_R52_20261217')])
archive=Path(os.environ.get('FPS_GMOD_PISTOLS','E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma'))
selected={'equip':'draw_first','idle':'idle','inspect':'inspect','reload':'reload','fire':'fire','last':'fire_last','empty':'reload_empty'}
records={'draw_first':78,'idle':75,'a_idle_active':57,'inspect':117,'reload':79,'fire':103,'fire_last':105,'reload_empty':81,'empty_offset':66}
def collect():
    path=here.parent/'GModMotion/study.py'
    argv=sys.argv
    try:
        sys.argv=[str(path),'--gma',str(archive),'--class-id','mg_iw9_decho','--out',str(work/'Study')]
        for name in records:sys.argv.extend(('--sequence',name))
        a=runpy.run_path(str(path))
    finally:sys.argv=argv
    I,H=a['I'],a['H'];par=np.array(a['parents'])
    if a['meta']['model_sha256']!='f07ef3c935fe5bcba6f8108e391812e821b78adba6d33844c091570ba4236be7':raise ValueError('Changed source')
    take={}
    for label,record in records.items():
        q=a['seq'][label]
        if H(q+I(q+60)+(2 if label=='empty_offset' else 0))!=record:raise ValueError('Unexpected variant')
        p=[];r=[]
        def buf(x,m):
            p.append(x);r.append(m)
        info=a['aggregate'](I(184)+100*record,observe_local=buf)
        weights=np.frombuffer(a['b'],'<f4',len(par),q+I(q+156)).copy()
        p,r=np.array(p),np.array(r)
        print(label,record,info['samples'],info['fps'],info['span'],hex(I(q+12)),np.unique(weights,return_counts=True))
        take[label]=(p,r,weights)
    idle,rot,_=take['idle'];dp,dr,weights=take['a_idle_active']
    # STUDIO_DELTA | STUDIO_POST. Only the non-zero base parameter endpoint at rest.
    wt=weights[None,:,None]
    rv=Rotation.from_matrix(dr.reshape(-1,3,3)).as_rotvec().reshape(dp.shape)
    blended=Rotation.from_rotvec((wt*rv).reshape(-1,3)).as_matrix().reshape(dr.shape)
    take['idle']=(idle[0]+dp*wt,rot[0]@blended,weights)
    # The layer is evaluated when the game changes the empty-offset parameter.
    base,rotation,mask=take['fire_last']
    shift,dr,wt=take['empty_offset']
    for j in range(len(par)):
        if wt[j]>0 and (np.linalg.norm(shift[0,j])>1.e-4 or np.linalg.norm(dr[0,j]-np.eye(3))>1.e-4):print('LAYER',a['names'][j],shift[:,j],wt[j])
    alpha=np.ones((len(base),1,1));alpha[0]=0.
    rv=Rotation.from_matrix(dr[0]).as_rotvec()
    correction=Rotation.from_rotvec((rv[None]*alpha*wt[None,:,None]).reshape(-1,3)).as_matrix().reshape(rotation.shape)
    take['fire_last']=(base+shift[0]*wt[:,None]*alpha,rotation@correction,mask)
    for name,key in selected.items():
        p,r,_=take[key]
        q=Rotation.from_matrix(r.reshape(-1,3,3)).as_quat().reshape((*r.shape[:2],4))
        (work/name).mkdir(exist_ok=True)
        np.savez(work/name/'native.npz',p=p,q=q,parents=par,names=a['names'])
        clip=Clip(name)
        pick=['j_wrist_le','j_wrist_ri','tag_pistol_offset','j_mag1','j_mag2','j_slide','tag_camera']
        h=clip.world(clip.p,clip.q)[:,[clip.names.index(t) for t in pick]]
        rdiff=np.degrees(Rotation.from_matrix((h[:,:,:, :][:,:,:3,:3]@h[0,:,:3,:3].transpose(0,2,1)).reshape(-1,3,3)).magnitude()).reshape(len(h),-1)
        print('  max relative rotations',rdiff.max(0).round(2),'end',rdiff[-1].round(2))
        for j,n in enumerate(pick):
            loc=h[:,j,:3,3];print(n,loc[0].round(2),loc.min(0).round(2),loc.max(0).round(2),loc[-1].round(2))
class Clip:
    def __init__(self,name):
        a=np.load(work/name/'native.npz');self.names=a['names'].tolist();self.par=a['parents'];self.p=a['p'];self.q=a['q']
        self.count=len(self.p);self.playback={'fire':50,'last':60}.get(name,30);self.duration=(self.count-1)/self.playback
        depths=np.zeros(len(self.par),int)
        for j,k in enumerate(self.par):
            if k>=0:depths[j]=depths[k]+1
        self.levels=[np.where(depths==i)[0] for i in range(1,depths.max()+1)]
    def world(self,p,q):
        shape=p.shape[:2]
        m=np.zeros((*shape,4,4));m[:,:,:3,3]=p;m[:,:,3,3]=1
        m[:,:,:3,:3]=Rotation.from_quat(q.reshape(-1,4)).as_matrix().reshape((*shape,3,3))
        for k in self.levels:m[:,k]=m[:,self.par[k]]@m[:,k]
        return m
    def sample(self,t):
        f=np.clip(np.atleast_1d(t)*self.playback,0,self.count-1);i=np.floor(f).astype(int);j=np.minimum(i+1,self.count-1)
        v=(f-i)[:,None,None]
        a=self.q[i];b=self.q[j]
        dot=(a*b).sum(2,keepdims=True)
        b=b*np.where(dot<0.,-1.,1.)
        alpha=np.maximum(np.arccos(abs(dot).clip(0,1)),1e-7)
        q=(np.sin((1-v)*alpha)*a+np.sin(v*alpha)*b)/np.sin(alpha)
        return self.world(self.p[i]*(1.-v)+self.p[j]*v,q)
if __name__=='__main__':collect()
