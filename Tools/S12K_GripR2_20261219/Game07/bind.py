from pathlib import Path
import os,sys,json,numpy as np,runpy
Z=Path(__file__).resolve().parent;O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
sys.path.insert(0,str(Z.parent))
import field as sdf
sdf.O=O
from hand import *

# Transform the seated Blender coordinates into the installed native bind pose.
D=read(A/'game.json');v=np.asarray(D['positions']);t=np.array(D['triangles'])
parts=np.array(D['parts']);motion=np.array(D['motion']);nr=np.array(D['normals'])
pose=read(O/'native.json')['pose'];bones={b['name']:b['world'] for b in sk['bones']}
xyz=v[t]
pts=xyz.copy();norm=nr.copy()
for m,kind in [('fixed',root),('mag',mag),('bolt','WPN_bolt'),('shade','WPN_bolt')]:
 ids=motion==m
 a,b,c=[np.array(z) for z in [pose[root],pose[kind],bones[kind]]]
 rot=lambda z:R.from_quat(z[3:7]).as_matrix()
 mat=rot(c)@rot(b).T@rot(a);off=c[:3]+rot(c)@rot(b).T@(a[:3]-b[:3])
 if m=='shade':off=.528*off+.472*np.array(bones[root][:3])
 pts[ids]=xyz[ids]@mat.T+off;norm[ids]=nr[ids]@mat.T
 if m=='mag':
  drop=(xyz[ids]@rot(a).T+(a[:3]-b[:3]))@rot(b)
  dnorm=nr[ids]@rot(a).T@rot(b)
# Local mapping with constant texel density on all surfaces.
cross=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
axis=np.abs(cross).argmax(1)
uv=np.zeros_like(xyz[:,:,:2])
for i in range(3):
 mask=axis==i;uv[mask]=xyz[mask][:,:,[j for j in range(3) if j!=i]]/3.84
param=np.zeros_like(uv);param[:,:,0]=np.array(D['tone'])[:,None]
param[:,:,1]=((parts=='Body')&(xyz[:,:,0].mean(1)<-1.10)&(axis==0))[:,None]
out=np.concatenate([pts,norm,uv,param,xyz[:,:,1:]],2)
out.astype('<f').tofile(O/'surface.bin')
np.concatenate([drop,dnorm,out[motion=='mag',:,6:]],2).astype('<f').tofile(O/'drop.bin')
(O/'groups.json').write_text(json.dumps([D['parts'],D['motion']]),'utf8')
fbx=np.load(O/'v9raw.npz');base=fbx['Basis'].astype(float)*[1.,-1.,1.]
morph={}
for k in read(O/'native.json')['morphs']:
 x=fbx[k]*[1.,-1.,1.]
 rows=np.where(np.abs(x-base).max(1)>.000001)[0];morph[k]=np.c_[base[rows],x[rows]].tolist()
print(len(morph),sum(map(len,morph.values())))
(A/'v9.json').write_text(json.dumps(morph,separators=(',',':')),'utf8')
