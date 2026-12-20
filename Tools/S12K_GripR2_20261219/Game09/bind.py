"""Map Photo09 presentation topology into the V7 grip envelope and actor bind space."""
import numpy as np, os,sys,json
from pathlib import Path
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
T=Path(__file__).resolve().parent
sys.path.insert(0,str(T.parent))
import field
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
G=O.parent/'Game07';field.O=G
import hand as h
h.sk=field.read(G/'final_skin.json')
d=np.load(O/'exterior.npz');v=d['v'].copy();t=d['t'].reshape(-1,3);n=d['n'];part=d['part'];tones=d['tone']
pieces=field.read(A/'pieces.json')
# Use the existing compressed support-arm skin as a local shrink-wrap cage.
# We keep every vertex outside the contact band at its approved location.
skin=h.Skin(1,True)
cloud=[]
for fam in h.families:
 for clip,frames in [('idle',slice(1)),('super_sprint_in',slice(0,42,2)),('super_sprint_out',slice(-52,None,2))]:
  a=h.source(clip,'Installed/'+fam)[frames]
  pts=skin.at(a).reshape(-1,3)
  pts=pts[(abs(pts[:,0])<2.1)&(pts[:,1]>18.)&(pts[:,1]<41.7)&(pts[:,2]>.46)&(pts[:,2]<7.34)]
  if len(pts):cloud.append(pts)
cage=cKDTree(np.unique(np.round(np.vstack(cloud),3),axis=0))
idx=np.unique(t[part=='Handguard'])
xy=v[idx];old=field.Field('fore')
# A continuous correction field keeps the knurling and the recessed bed together.
def smooth(t):
 t=t.clip(0.,1.);return t*t*(3.-2.*t)
# Evaluate along the existing normal profile. Weight tapers to zero outside the hand.
# Collapse only the excess over the previous live surface, not the full new relief.
dis=cage.query(xy)[0]
w=smooth((.575-dis)/.394)
sel=w>0
surf=xy[sel];gap=old(surf)
grad=old.grad(surf);grad/=np.maximum(1e-6,np.linalg.norm(grad,axis=1,keepdims=True))
adjust=(np.maximum(gap-.008,0.).clip(0.,.161)*w[sel])[:,None]*grad
delta=np.zeros_like(v);delta[idx[sel]]=-adjust
# Soften the contact taper on the broad skin only. Preserve the original cell heights.
ofs=0
for key,count,slot in pieces['nodes']:
 if key.startswith('Handguard | smooth'):
  surface=t[ofs:ofs+count];ids=np.unique(surface)
  i=surface.ravel();j=surface[:,[1,2,0]].ravel()
  for _ in range(2):
   acc=np.zeros_like(delta);np.add.at(acc,i,delta[j]);np.add.at(acc,j,delta[i])
   cnt=np.bincount(np.r_[i,j],minlength=len(v))
   delta[ids]=.76*delta[ids]+.24*(acc[ids]/cnt[ids,None].clip(1))
 ofs+=count
# Translate the custom shading normals with their local face, including cell facets.
def un(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-12)
def fn(x):
 a,b,c=x[:,0],x[:,1],x[:,2]
 return un(np.cross(b-a,c-a))
f0=fn(v[t]);v+=delta;xyz=v[t];f1=fn(xyz)
turn=np.cross(f0,f1)
phi=np.arctan2(np.linalg.norm(turn,axis=1),(f0*f1).sum(1))
n=n@Rotation.from_rotvec(un(turn)*phi[:,None]).as_matrix().transpose(0,2,1)
n=un(n)
table=h.sk['bones'];ref=next(b['world']for b in table if b['name']=='WPN_root')
rot=Rotation.from_quat(ref[3:7]).as_matrix()
vertices=v@rot.T+ref[:3];norm=n@rot.T
# Preserve the three channels consumed by the SM6 receiver shader. Local scratch
# coordinates are continuous across the flat and grip textures track the material.
axis=np.abs(f1).argmax(1);uv=np.zeros_like(xyz[:,:,:2])
for i in range(3):
 sel=axis==i
 uv[sel]=xyz[sel][:,:,[j for j in range(3) if j!=i]]/3.84
params=np.zeros_like(uv);params[:,:,0]=tones[:,None]
params[:,:,1]=((part=='Body')&(xyz[:,:,0].mean(1)<-1.10)&(axis==0))[:,None]
attrs=np.concatenate((norm,uv,params,xyz[:,:,1:]),axis=2)
vertices.astype('<f').tofile(O/'vertices.bin')
attrs.astype('<f').tofile(O/'corner.bin');t.astype('<i4').tofile(O/'index.bin')
(O/'slots.json').write_text(json.dumps(part.tolist(),separators=(',',':')),'utf8')
np.savez_compressed(A/'exterior.npz',v=v,t=t,n=n,part=part,tone=tones,uv=uv,parameters=params)
(A/'binding.json').write_text(json.dumps(dict(verts=len(v),triangles=len(t),body='WPN_root',sections=pieces['parts'],grip_cage_vertices=len(cage.data),contact_adjusted=int((np.linalg.norm(delta,axis=1)>.0001).sum())),indent=2),'utf8')
print('V9_BIND',len(vertices),len(t),pieces['parts'])
