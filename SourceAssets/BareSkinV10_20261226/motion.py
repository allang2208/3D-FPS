from verify import *
sys.path.insert(0,str(ROL))
import jc
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
class View:
    def __init__(self,a,new):
        if new:
            v,t,n,uv,mat,morph,_=unpack(a)
        else:
            v=a.v;t=a.t;n=a.n;uv=a.uv;morph={name:(a.lookup[m['v']],m['d'])for name,m in a.morph.items()}
        self.v=v;self.t=t;self.n=n;self.uv=uv;self.morph=morph
        self.p=v['p'].astype(float)
        self.bones=a.bones
        self.names=list(a.bones)
        self.rt=Rotation.from_quat([b['q'] for b in a.bones.values()]).as_matrix()
        self.pt=np.array([b['t']for b in a.bones.values()])
        self.driver=jc.Driver(a.bones,morph)
        self.b=v['bone'];self.w=v['w']
        self.dom=np.array(self.names)[self.b[np.arange(len(v)),self.w.argmax(1)]]
        self.tip=np.array(['_03_' in s for s in self.dom])
        _,self.weld=np.unique(self.p.round(4),axis=0,return_inverse=True)
        self.sign=np.sign((geom(self.p,t)*n.mean(1)).sum())
        d=np.minimum.reduce([np.linalg.norm(self.p-np.array(a.bones['hand_'+s]['t']),axis=1)for s in 'lr'])
        self.wrist=d[t].max(axis=1)<5.
        self.arm=d[t].max(axis=1)<20.
        self.active=[(i,np.flatnonzero(self.w[:,i]>0))for i in range(self.w.shape[1])if np.any(self.w[:,i]>0)]
    def deform(self,frame):
        pose={k:(np.array(v[:3]),v[3:])for k,v in frame.items()}
        x=self.p.copy()
        for name,w in self.driver.weights(pose).items():
            if name in self.morph and w>.001:
                j,d=self.morph[name]
                x[j]+=d*w
        rr=Rotation.from_quat([pose[n][1]for n in self.names]).as_matrix()@self.rt.transpose(0,2,1)
        q=np.array([pose[n][0]for n in self.names])-np.einsum('nij,nj->ni',rr,self.pt)
        A=np.zeros((len(x),3,3));T=np.zeros_like(x)
        for i,j in self.active:
            A[j]+=rr[self.b[j,i]]*self.w[j,i,None,None]
            T[j]+=q[self.b[j,i]]*self.w[j,i,None]
        self.linear=A
        posed=np.einsum('nij,nj->ni',A,x)+T
        n=unit(np.einsum('ntij,ntj->nti',A[self.t],self.n))
        fn=unit(geom(posed,self.t))*self.sign
        dot=(fn*n.mean(1)).sum(1)
        bad=dot<-.01
        g=geom(posed,self.t)*self.sign
        vn=np.zeros((self.weld.max()+1,3))
        for col in self.weld[self.t].T:np.add.at(vn,col,g)
        gd=(unit(g)*unit(vn)[self.weld[self.t]].mean(1)).sum(1)
        fold=gd<0
        pos=posed[self.t].mean(1)
        # Camera +X after mesh yaw 90, conservative 120 horizontal and 90 vertical projection.
        in_view=(pos[:,1]<0)&(abs(pos[:,0])< -pos[:,1]*1.732)&(abs(pos[:,2])< -pos[:,1])
        return posed,n,dict(hand=int((bad&self.arm).sum()),wrist=int((bad&self.wrist).sum()),min_dot=float(dot[self.wrist].min()),fold_hand=int((fold&self.arm).sum()),fold_wrist=int((fold&self.wrist).sum()),front_wrist=int((fold&self.wrist&in_view).sum()),front_hand=int((fold&self.arm&in_view).sum()))
def run(path):
    data=load(path);k=key(data['mesh']);a=Mesh(k)
    before=View(a,False);after=View(a,True)
    new_tip=after.tip
    idx=np.flatnonzero(before.tip)[cKDTree(before.p[before.tip]).query(after.p[new_tip])[1]]
    if len(before.p)==len(after.p):idx=np.flatnonzero(before.tip)
    rows=[]
    dest=W/'posed';dest.mkdir(exist_ok=True)
    for i,(fi,frame) in enumerate(data['frames'].items()):
        p0,n0,s0=before.deform(frame)
        p1,n1,s1=after.deform(frame)
        delta=np.linalg.norm(p1[new_tip]-p0[idx],axis=1)*10
        rows.append(dict(key=fi,before=s0,after=s1,tip95=float(np.percentile(delta,95)),tipMax=float(delta.max())))
        if i in (0,len(data['frames'])//2):
            np.savez_compressed(dest/(path.stem+'_'+str(i)+'.npz'),p0=p0,n0=n0,t0=before.t,u0=before.uv,p1=p1,n1=n1,t1=after.t,u1=after.uv)
    print(path.stem,len(rows),'wrist',max(r['before']['wrist']for r in rows),max(r['after']['wrist']for r in rows),'hand',max(r['before']['hand']for r in rows),max(r['after']['hand']for r in rows),'tip95',round(max(r['tip95']for r in rows),2),flush=True)
    save(W/'motion'/path.name,dict(mesh=data['mesh'],sequence=data['pk'],rows=rows))
if __name__=='__main__':
    import multiprocessing
    files=sorted((W/'poses').glob('*.json'))
    if len(sys.argv)>1:files=[f for f in files if any(s in f.stem for s in sys.argv[1:])]
    assert files
    with multiprocessing.Pool(4) as pool:pool.map(run,files)
