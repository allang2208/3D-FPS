"""Keep the V9 grip and revised F10 receiver intact. Replace only the upper front section."""
from pathlib import Path
from scipy.spatial.transform import Rotation
import json,os,numpy as np
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
s=np.load(A/'front.npz')
v,t,n,uv,occ=[s[k] for k in ('v','t','n','uv','occ')]
p=np.zeros_like(uv);p[:,:,0]=s['tone'][:,None]
p[:,:,1]=-np.minimum(.91,occ*1.06)
tr=next(b['world']for b in json.loads((O.parent/'Game07/final_skin.json').read_text('utf8'))['bones'] if b['name']=='WPN_root')
rot=Rotation.from_quat(tr[3:7]).as_matrix()
xyz=v[t]
coords=v@rot.T+tr[:3];attrs=np.concatenate([n@rot.T,uv,p,xyz[:,:,1:]],2)
coords.astype('<f').tofile(O/'vertices.bin');t.astype('<i4').tofile(O/'index.bin');attrs.astype('<f').tofile(O/'corner.bin')
(O/'slots.json').write_text(json.dumps(['GasTube']*len(t),separators=(',',':')),'utf8')
print('F11_FRONT',len(v),len(t))
