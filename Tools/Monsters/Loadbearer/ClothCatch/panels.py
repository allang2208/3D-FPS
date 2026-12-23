"""Extend the front cloth surface through the old rigid band; retain UVs, seams, folded normals and skeleton."""
from pathlib import Path
import numpy as np,sys,json
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix,csgraph,diags
from scipy.ndimage import gaussian_filter
root=Path(sys.argv[1]);b=root/'Master'
data=dict(np.load(root/'Inputs/unbound.npz'));p=np.load(root/'Inputs/panels.npz')
v,w,t,section=[data[k] for k in ('V','W','T','sections')]
x,y,z=v.T;names=list(json.loads((b/'bind.json').read_text()))
def ease(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)
e=np.sort(np.vstack([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]),axis=1)
e=np.unique(e,axis=0)
G=coo_matrix((np.linalg.norm(v[e[:,0]]-v[e[:,1]],axis=1),tuple(e.T)),shape=(len(v),len(v))).tocsr()
G+=G.T
# The character mesh is fused just above the right knee. Use components
# below the bridge as seeds and grow only through the original folded panel.
sub=np.where(z<80.)[0]
_,comp=csgraph.connected_components(G[sub][:,sub],directed=False)
seed=sub[comp==comp[np.linalg.norm(v[sub]-[-4,20,32],axis=1).argmin()]]
other=np.setdiff1d(sub,seed)
def travel(start):return csgraph.dijkstra(G,indices=start,min_only=True,limit=95)
d=travel(seed);leg=travel(other)
ap=w[:,names.index('apron_01')]+w[:,names.index('apron_02')]
front=(d<61.)&(d<leg+4.)&(z<120.)&(y<43.)&(x>=-43)&(x<=33)&(y>=-17.)
front[seed]=True
# Retain a buffer on the seam. The first two fixed rows stay on the same
# skin as the adjacent surface. Do not transfer leg weights through a fold.
front[t[front[t].all(1)].ravel()]=True
mask=front[t].all(1)
ids=np.unique(t[mask]);front[:]=False;front[ids]=True
section[mask]=1
border=np.intersect1d(ids,np.unique(t[~mask]))
rim=travel(border)
old=w.copy()
def apron_weights(heights):
    low=ease((109.-heights)/43.)
    belt=ease((heights-91.)/34.)
    q=np.zeros((len(heights),len(names)))
    q[:,names.index('pelvis')]=belt
    q[:,names.index('apron_01')]=(1.-low)*(1.-belt)
    q[:,names.index('apron_02')]=low*(1.-belt)
    return q
def four(q):
    np.put_along_axis(q,np.argsort(-q)[:,4:],0.,axis=1)
    return q/q.sum(1,keepdims=True)
# Blend across a narrow geodesic strip only at the top and the two
# stitched lateral edges. Inside layers share the longitudinal weights.
alpha=ease((rim[ids]+1.)/12.)
alpha=np.maximum(alpha,1.-ease((z[ids]-73.)/10.))
w[ids]=four(w[ids]*(1.-alpha[:,None])+apron_weights(z[ids])*alpha[:,None])
# Remove ankle contamination below the rear belt. Preserve the old seam.
oldpanels=np.unique(t[(section==1)&~mask])
rear=oldpanels[y[oldpanels]>96.]
waist=np.eye(len(names))[names.index('pelvis')]
u=ease((79.-z[rear])/14.)[:,None]
w[rear]=four(w[rear]*(1.-u)+u*waist)
# Rounded single-layer rest mid-surface. One coherent normal field through
# the folds, with slightly finer longitudinal spacing at the origin of motion.
rows=21;cols=15
U,V=np.meshgrid(np.linspace(-43.,33.,cols),np.linspace(5.8,120.,rows))
grid=np.c_[U.ravel(),V.ravel()]
dist,near=cKDTree(v[ids][:,[0,2]]).query(grid,k=22)
weights=1./(1.+dist**2*.08);weights/=weights.sum(1,keepdims=True)
mid=gaussian_filter((y[ids[near]]*weights).sum(1).reshape(rows,cols),(.78,.83))
sim=np.c_[grid[:,0],mid.ravel(),grid[:,1]]
uvw=(grid-grid.min(0))/(grid.max(0)-grid.min(0))
pw=apron_weights(grid[:,1])
# Fixed border controls transmit the same waist/leg displacement to the solver.
pin=np.maximum(ease((grid[:,1]-99.)/15.),ease((grid[:,1]-70.)/10.)*ease((abs(grid[:,0]+5.)-24.)/11.))
pw=four(pw*(1.-pin[:,None])+np.einsum('ij,ijk->ik',weights,w[ids[near]])*pin[:,None])
tri=[]
for row in range(rows-1):
    for col in range(cols-1):
        a=row*cols+col;b0=a+1;c=a+cols;d0=c+1
        tri.extend([(a,b0,d0),(a,d0,c)] if (row+col)%2 else [(a,b0,c),(b0,d0,c)])
start=p['bounds'][1,0];off=len(sim)-start
rest=p['points'][start:];q=p['W'][start:].copy()
rearrows=rest[:,1]>96.
u=ease((79.-rest[rearrows,2])/14.)[:,None]
q[rearrows]=four(q[rearrows]*(1.-u)+u*waist)
bounds=p['bounds'].copy();bounds[0]=[0,rows,cols,0];bounds[1:,0]+=off
np.savez_compressed(b/'panels.npz',sections=section,points=np.vstack([sim,rest]),W=np.vstack([pw,q]),
    T=np.vstack([tri,p['T'][p['T'][:,0]>=start]+off]),uv=np.vstack([uvw,p['uv'][start:]]),bounds=bounds)
np.savez_compressed(b/'unbound.npz',**data)
report=dict(front_vertices=len(ids),front_faces=int(mask.sum()),proxy_vertices=len(sim)+len(rest),fixed_band_cm=[105,120],
            old_proxy_top_cm=81,front_bounds_cm=[v[ids].min(0).tolist(),v[ids].max(0).tolist()],seam=len(border))
print(report)
(root/'Receipts/panels.json').write_text(json.dumps(report,indent=2))
