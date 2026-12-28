"""Occlusion for the clean metalwork and timber, excluding the retired relief."""
from paths import *
import numpy as np,json,pickle
from form import unit
from occlusion import make_embree_scene,vec,mix3
rng=np.random.default_rng(42264)
def main():
    pieces=pickle.load((OLD/'seated.pkl').open('rb'))
    keep=[p for p in pieces if int(p['name'][:2])<30 and int(p['name'][:2])!=15]
    with (WORK/'seated.pkl').open('wb') as f:pickle.dump(keep,f,protocol=4)
    geo=np.vstack([p['v'][p['f']] for p in keep])
    scene,mesh=make_embree_scene(geo.reshape(-1,3),np.arange(geo.size//3,dtype='i').reshape(-1,3),np.arange(len(geo)))
    for i in range(2):
        data=np.load(OLD/f'bake{i}.npz')
        p,n=data['p'],data['n']
        r=np.load(OLD/f'raster{i}.npz');ids,ab=r['ids'],r['ab']
        ao=np.load(OLD/f'ao{i}.npy')
        if i==0:active=ids>=0
        else:
            lo=p.min(1);hi=p.max(1)
            active=(ids>=0)&((hi[:,0]>315)&(lo[:,0]<818)|(hi[:,0]>905))[ids]
        for j in range(0,4096,64):
            sl=slice(j,j+64);s=active[sl];indices=ids[sl][s]
            if not len(indices):continue
            u,v=ab[sl][s].T
            pt=mix3(p,indices,u,v);nm=unit(mix3(n,indices,u,v))
            x=unit(np.cross(nm,np.where(np.abs(nm[:,2:])>.91,np.array([[0,1,0]],'f'),np.array([[0,0,1]],'f'))))
            y=np.cross(nm,x)
            origins=vec(pt+nm*.017)
            phase=rng.random(len(pt),dtype='f')*6.283185;oc=np.zeros(len(pt),'f')
            for a in range(24):
                radius=np.sqrt((a+.5)/24);ang=phase+2.399963*a
                dirs=vec(nm*np.sqrt(1-radius*radius)+x*(radius*np.cos(ang))[:,None]+y*(radius*np.sin(ang))[:,None])
                hit=scene.run(origins,dirs,output=1)
                oc+=np.where(hit['primID']<0,0.,np.maximum(0.,1.-hit['tfar']/6.5))
            ao[sl][s]=np.maximum(.035,1.-oc/24)
        np.save(WORK/f'ao{i}.npy',ao)
        print('contact',i,flush=True)
if __name__=='__main__':main()
