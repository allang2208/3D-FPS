"""Recess the backing below the lowest V9 fitted peaks, without shifting hand contact points."""
from pathlib import Path
from scipy.spatial.transform import Rotation
import json,os,numpy as np
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
s=np.load(A.parent/'Finish10/exterior.npz')
mask=s['part']=='Handguard'
v=s['v'].copy();t=s['t'][mask];n=s['n'][mask];uv=s['uv'][mask];p=s['parameters'][mask]
nodes=json.loads((A.parent/'Game09/pieces.json').read_text('utf8'))['nodes']
k=0;notes=[];mid=.08;floor=1.229
for name,count,slot in nodes:
 if slot!='Handguard':continue
 ii=t[k:k+count];nn=n[k:k+count];k+=count
 ids=np.unique(ii);x=v[ids,0]-mid;sg=np.sign(x.mean())
 if name.startswith('Lowered stipple bed'):
  # The old contact warp pulled a corner of the very long cap into the diamond field.
  # Keep the inner contour and seat. Split the face normal from the rounded rim.
  top=ids[abs(x)>1.233]
  cap=np.isin(ii,top).all(1)
  v[top,0]=mid+sg*floor
  nn[cap]=[sg,0.,0.]
 elif name.startswith('Fore-end | bias knurl'):
  groups=ii.reshape(-1,18)
  tips=groups.max(1)
  if len(ids)!=len(tips)*5 or np.any((groups==tips[:,None]).sum(1)!=4):raise ValueError(name)
  bases=np.setdiff1d(ids,tips)
  # Sink only the hidden footprint. Preserve the V9 facet normals and fitted ridge positions.
  v[bases,0]=mid+sg*np.minimum(abs(v[bases,0]-mid),floor-.003)
  notes.append(dict(side=int(sg),diamonds=len(tips),lowest_tip=float(abs(v[tips,0]-mid).min()),backing=floor))
if k!=len(t) or len(notes)!=2:raise ValueError('Unexpected handguard groups')
ids,ix=np.unique(t,return_inverse=True);v=v[ids];t=ix.reshape(-1,3)
np.savez_compressed(A/'handguard.npz',v=v,t=t,n=n,uv=uv,parameters=p)
(A/'bed.json').write_text(json.dumps(notes,indent=2),'utf8')
tr=next(b['world']for b in json.loads((O.parent/'Game07/final_skin.json').read_text('utf8'))['bones'] if b['name']=='WPN_root')
rot=Rotation.from_quat(tr[3:7]).as_matrix()
xyz=v[t]
coords=v@rot.T+tr[:3];attrs=np.concatenate([n@rot.T,uv,p,xyz[:,:,1:]],2)
coords.astype('<f').tofile(O/'vertices.bin');t.astype('<i4').tofile(O/'index.bin');attrs.astype('<f').tofile(O/'corner.bin')
(O/'slots.json').write_text(json.dumps(['Handguard']*len(t),separators=(',',':')),'utf8')
print('F11_BED',len(v),len(t),notes)
