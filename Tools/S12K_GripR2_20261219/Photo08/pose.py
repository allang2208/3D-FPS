"""Build review transforms from the V9 bones and actual AKM_R2 compressed clip samples."""
import sys,os,json,numpy as np
from pathlib import Path
from scipy.spatial.transform import Rotation as R
Z=Path(__file__).resolve().parents[1];P=Z.parents[1];O=P/'Work'/Z.name;G=O/'Game07';W=O/'Photo08'
sys.path.insert(0,str(Z))
from hand import chain,names
sk=json.loads((G/'final_skin.json').read_text('utf8'))
def matrix(p,r):
 m=np.eye(4);m[:3,3]=p;m[:3,:3]=r;return m
def tr(t):return matrix(t[:3],R.from_quat(t[3:7]).as_matrix())
flip=np.diag([1.,-1.,1.,1.])
ref={n:np.linalg.inv(tr(sk['reference'][n]))for n in names}
for clip in ['idle','inspect']:
 data=np.fromfile(G/'Installed/base'/(clip+'.bin'),'<f').reshape(-1,len(names),10).astype(float)
 p,r,_,_=chain(data)
 for j in range(0,len(data),18):
  key=clip+str(j)
  root=np.linalg.inv(matrix(p['WPN_root'][j],r['WPN_root'][j]))
  transforms={n:flip@root@matrix(p[n][j],r[n][j])@ref[n]@flip for n in names}
  eye=(flip@root)[:3,3];forward=(flip@root)[:3,:3]@[0,-1.,0];up=(flip@root)[:3,:3]@[0,0,1.]
  print(key,eye.round(1),forward.round(2),up.round(2),(flip@root@np.r_[p['hand_l'][j],1])[:3].round(1))
  np.savez(W/(key+'.npz'),eye=eye,forward=forward,up=up,**transforms)
