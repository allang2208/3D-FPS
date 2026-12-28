from form import WORK,SHEETS,ROOT,unit
import numpy as np, numba, time,json,sys,cv2
sys.path.insert(0,str(ROOT/'Tools/Weapons/LMG201Upgrade_V3_20261221'))
from lmg201_v3_baker import make_embree_scene,vec,mix3
N=4096
@numba.njit
def raster(uv):
    ids=np.full((N,N),-1,np.int32);ab=np.zeros((N,N,2),np.float32);over=0
    for k,q in enumerate(uv):
        x,y=q[0]
        a,b=q[1]-q[0];c,d=q[2]-q[0];det=a*d-b*c
        if abs(det)<1e-8:continue
        for j in range(max(0,int(np.ceil(q[:,1].min()))),min(N,int(np.floor(q[:,1].max()))+1)):
            for i in range(max(0,int(np.ceil(q[:,0].min()))),min(N,int(np.floor(q[:,0].max()))+1)):
                u=((i-x)*d-(j-y)*c)/det
                v=((j-y)*a-(i-x)*b)/det
                if min(u,v,1-u-v)>=-1e-6:
                    if ids[j,i]>=0 and min(u,v,1-u-v)>1.e-4 and min(ab[j,i,0],ab[j,i,1],1.-ab[j,i].sum())>1.e-4:over+=1
                    ids[j,i]=k;ab[j,i,0]=u;ab[j,i,1]=v
    return ids,ab,over
def main():
    blocks=[np.load(WORK/f'bake{i}.npz') for i in range(3)]
    geom=np.concatenate([b['p'] for b in blocks],axis=0)
    scene,mesh=make_embree_scene(geom.reshape(-1,3),np.arange(geom.size//3,dtype='i').reshape(-1,3),np.arange(len(geom)))
    for i in (0,1,2):
        p,n,uv=[blocks[i][q] for q in ['p','n','uv']]
        ids,ab,over=raster(uv.astype('d')*N-.5)
        count=(ids>=0).sum()
        q=dict(islands=int(len(p)),pixels=int(count),overlap=int(over),coverage=round(count/N**2,6))
        print('UV',i,q,flush=True)
        (WORK/f'uv{i}.json').write_text(json.dumps(q))
        np.savez(WORK/f'raster{i}.npz',ids=ids,ab=ab)
        previous=WORK.parent/'R2'/f'ao{i}.npy'
        incremental=previous.exists() and (WORK.parent/'R2'/'parts.pkl').exists()
        ao=np.load(previous) if incremental else np.ones((N,N),np.float32)
        unchanged=None
        if incremental:
            old=np.load(previous.parent/f'bake{i}.npz')
            unchanged=np.all(old['p']==p,axis=(1,2))&np.all(old['n']==n,axis=(1,2))
            if not np.array_equal(old['uv'],uv):unchanged=None
            # Retain old occlusion only outside the support radius of every corrected profile.
            lo=p.min(1);hi=p.max(1)
            untouched=(((lo[:,0]>570)&(hi[:,0]<625)&(hi[:,2]<57))|
                       ((lo[:,0]>712)&(hi[:,0]<821))|
                       ((hi[:,0]<312)&(hi[:,2]<31))|
                       ((lo[:,0]>348)&(hi[:,0]<530)&(hi[:,2]<25)))
            if unchanged is not None:unchanged &= untouched
        rng=np.random.default_rng(129)
        t=time.time()
        for start in range(0,N,64):
            sub=ids[start:start+64];sel=sub>=0
            if unchanged is not None:sel &= ~unchanged[sub]
            k=sub[sel];u,v=ab[start:start+64][sel].T
            if len(k)==0:continue
            pt=mix3(p,k,u,v);nm=unit(mix3(n,k,u,v))
            x=unit(np.cross(nm,np.where(np.abs(nm[:,2:])>.91,np.array([[0,1,0]],'f'),np.array([[0,0,1]],'f'))))
            y=np.cross(nm,x)
            origins=vec(pt+nm*.017)
            phase=rng.random(len(k),dtype='f')*6.283185
            occ=np.zeros(len(k),'f')
            for a in range(24):
                radius=np.sqrt((a+.5)/24);ang=phase+2.399963*a
                dirs=vec(nm*np.sqrt(1-radius*radius)+x*(radius*np.cos(ang))[:,None]+y*(radius*np.sin(ang))[:,None])
                hit=scene.run(origins,dirs,output=1)
                occ+=np.where(hit['primID']<0,0.,np.maximum(0.,1.-hit['tfar']/6.5))
            ao[start:start+64][sel]=np.maximum(.035,1.-occ/24)
            if start%1024==0: print(SHEETS[i],start,round(time.time()-t,1),flush=True)
        np.save(WORK/f'ao{i}.npy',ao)
        print(i,'done',round(time.time()-t,1),flush=True)
if __name__=='__main__':main()
