"""Preserve the original loose hems. Triangulate three independent simulation surfaces."""
from pathlib import Path
import numpy as np,sys,json
from scipy.sparse import coo_matrix,csgraph
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter
base=Path(sys.argv[1])/'Master'
data=np.load(base/'skin.npz');v=data['V'];w=data['W'];t=data['T']
e=np.vstack([t[:,[0,1]],t[:,[1,2]],t[:,[0,2]]])
g=coo_matrix((np.ones(len(e)),tuple(e.T)),shape=(len(v),len(v))).tocsr()
subset=np.flatnonzero(v[:,2]<79.)
_,labels=csgraph.connected_components(g[subset][:,subset],directed=False)
sim=[];faces=[];skin=[];coords=[];anchors=[];bounds=[];sections=np.zeros(len(t),int)
for key,spot,across,row,count in [('front',[0,32,24],0,13,12),('rear',[-12,113,42],0,11,10),('side',[-81,30,48],1,10,15)]:
    i=np.argmin(np.linalg.norm(v[subset]-spot,axis=1))
    ids=subset[labels==labels[i]]
    samples=v[ids];weights=w[ids]
    mask=np.isin(t,ids).all(1)
    sections[mask]=1
    plane=samples[:,[across,2]]
    zmin=plane[:,1].min()-1.5
    zmax=81.
    x0,x1=plane[:,0].min()-2,plane[:,0].max()+2
    U,V=np.meshgrid(np.linspace(x0,x1,count),np.linspace(zmin,zmax,row))
    grid=np.c_[U.ravel(),V.ravel()]
    d,src=cKDTree(plane).query(grid,k=12)
    alpha=1./(1.+d*d*.065);alpha/=alpha.sum(1,keepdims=True)
    Pw=np.einsum('ij,ijk->ik',alpha,weights[src])
    Pw[Pw<.02]=0
    np.put_along_axis(Pw,np.argsort(-Pw)[:,4:],0.,axis=1)
    Pw/=Pw.sum(1,keepdims=True)
    xyz=np.zeros((len(grid),3));xyz[:,[across,2]]=grid
    xyz[:,1-across]=gaussian_filter(np.sum(samples[src,1-across]*alpha,1).reshape(U.shape),.92).ravel()
    first=len(sim)
    for y in range(row-1):
        for x in range(count-1):
            a=first+y*count+x;b=a+1;c=a+count;d=c+1
            pair=[(a,b,d),(a,d,c)] if (y+x)%2 else [(a,b,c),(b,d,c)]
            faces.extend(pair if key=='front' else [p[::-1] for p in pair])
    sim.extend(xyz);skin.extend(Pw)
    coords.extend((grid-[x0,zmin])/[x1-x0,zmax-zmin])
    bounds.append([first,row,count,across])
    anchors.append(dict(name=key,count=len(ids),faces=int(mask.sum()),sim=len(grid),top=zmax,bottom=zmin))
np.savez_compressed(base/'panels.npz',sections=sections,points=sim,T=faces,W=skin,uv=coords,bounds=bounds)
(base.parent/'Receipts/panels.json').write_text(json.dumps(anchors,indent=2))
print(anchors)
