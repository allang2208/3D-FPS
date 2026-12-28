"""Project JC offsets to artist-authored lower tiers without touching their topology or UVs."""
from measure import *
import struct
def dot(a,b):return (a*b).sum(-1)
def transfer(x,h,t):
    # Project onto the closest matching skin surface within the material island.
    # Use the nearest triangle interior or edge, not the nearest vertex.
    tri=h[t].astype(float)
    major=Tree(tri.mean(1)).query(x,k=min(32,len(t)))[1]
    if major.ndim==1:major=major[:,None]
    u=tri[major]
    a,b,c=u[:,:,0],u[:,:,1],u[:,:,2]
    r=x[:,None,:]-a;e=b-a;f=c-a
    ee=dot(e,e);ff=dot(f,f);ef=dot(e,f);er=dot(e,r);fr=dot(f,r)
    det=ee*ff-ef*ef
    v=(ff*er-ef*fr)/np.maximum(1.e-22,det)
    w=(ee*fr-ef*er)/np.maximum(1.e-22,det)
    xyz=np.stack([1.-v-w,v,w],axis=-1)
    delta=dot(e*v[...,None]+f*w[...,None]-r,e*v[...,None]+f*w[...,None]-r)
    delta[(xyz.min(2)<0)|(det<=1.e-22)]=np.inf
    for i in range(3):
        j=(i+1)%3
        d=u[:,:,j]-u[:,:,i];r=x[:,None,:]-u[:,:,i]
        a=np.clip(dot(d,r)/np.maximum(1.e-22,dot(d,d)),0.,1.)
        err=d*a[...,None]-r;ds=dot(err,err);mask=ds<delta
        delta[mask]=ds[mask]
        ww=np.zeros_like(xyz);ww[:,:,i]=1-a;ww[:,:,j]=a
        xyz[mask]=ww[mask]
    i=np.arange(len(x));j=delta.argmin(1)
    return t[major[i,j]],xyz[i,j],np.sqrt(delta[i,j])
def parts(q):
    slots=np.full(len(q.v),-1)
    for p in q.parts:
        if p.skin:slots[(q.v['id']>=p.first)&(q.v['id']<p.first+p.num)]=p.mat
    assert (slots>=0).all()
    return slots
def generate(k):
    m=read(V/'survey/data'/(k+'.bin'));root=m.lod[0];slot=parts(root)
    channels=sorted(active(root))
    target=V/'project';target.mkdir(exist_ok=True)
    for q in m.lod[1:]:
        slots=parts(q)
        unique,inv=np.unique(q.v['p'],axis=0,return_inverse=True);inv=np.ravel(inv)
        ni=np.zeros((len(q.v),3),int);wt=np.zeros((len(q.v),3));error=np.zeros(len(q.v))
        for n in np.unique(slots):
            s=slots==n
            ni[s],wt[s],error[s]=transfer(q.v['p'][s].astype(float),root.v['p'],root.t[slot[root.t[:,0]]==n])
        assert np.isfinite(wt).all() and np.max(abs(wt.sum(1)-1))<1e-7
        out=target/f'{k}_{q.l}.bin'
        with out.open('wb')as f:
            f.write(struct.pack('<ii',len(unique),len(channels)));f.write(unique.astype('<f4').tobytes())
            for ch in channels:
                d=(matrix(root,ch)[ni]*wt[:,:,None]).sum(1)
                # Weld UV splits before writing a MeshDescription vertex displacement.
                blended=np.zeros((len(unique),3));np.add.at(blended,inv,d);blended/=np.bincount(inv)[:,None]
                raw=ch.encode('ascii');f.write(struct.pack('<i',len(raw)));f.write(raw)
                f.write(blended.astype('<f4').tobytes())
        print(k,q.l,len(unique),len(channels),'surface error mm',np.round(np.percentile(error*10,[50,95,100]),5))
if __name__=='__main__':
    for line in (V/'bakeNative.txt').read_text().splitlines():generate(line.split()[0])
