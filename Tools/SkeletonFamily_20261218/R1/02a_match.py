"""Recover the live per-family mesh-space pose from corresponding legacy surfaces."""
from pathlib import Path
import numpy as np,cv2,json
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
from scipy.optimize import least_squares
from PIL import Image,ImageDraw
t=Path(__file__).resolve().parent;w=t.parents[2]/'Work'/t.parent.name/t.name
src=w/'Donors';catalog=json.loads((src/'donors.json').read_text())
def load(k):
 d=np.load(src/(k+'.npz'));return [d[i] for i in ('p','f','m')]
def sections(k):
 p,f,m=load(k)
 first=1 if k in ('ue_m16a2','ue_a762','ue_m249','ue_pkm_lowpoly','ue_lmg201') else 0
 return [np.unique(p[f[m==j].ravel()],axis=0) for j in range(first,first+3)]
original=sections('ue_m4a1')
result={}
def plot(name,q,f,ad):
 X=np.column_stack([q[:,0]+6.,2.6-q[:,2]])*19+[0,23]
 coords=np.int32(X)
 im=np.full((261,560,3),29,dtype='u1')
 key=['#555','#eea']
 for j in q[f,1].mean(1).argsort():
  cv2.fillConvexPoly(im,coords[f[j]],(241,153,68) if ad[j] else (107,124,138))
 im=Image.fromarray(im)
 ImageDraw.Draw(im).text((8,6),name,fill='white')
 return im
full=Image.new('RGB',(1680,1305))
for idx,k in enumerate(catalog):
 p,f,m=load(k)
 if k=='ue_qbz191':
  R=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
  C=np.array([.0688,-6.5,6.15])
 elif k=='ue_svch':
  R=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
  C=np.array([-.5,-3.78,5.93])
 else:
  dest=sections(k)
  theta=0 if k in ('ue_m4a1','ue_akm','red') else (90 if k in ('ue_hk416','ue_m870','ue_super90') else -90)
  R=Rotation.from_euler('z',theta,degrees=True).as_matrix().T
  C=dest[2].mean(0)-original[2].mean(0)@R
  trees=[cKDTree(s) for s in dest]
  P=[original[0][original[0][:,0]>4][::4],original[1][::2],original[2][::2]]
  def residual(v):
   rot=R@Rotation.from_rotvec(v[:3]).as_matrix().T
   return np.concatenate([tree.query(s@rot+C+v[3:])[0] for tree,s in zip(trees,P)])
  x=least_squares(residual,np.zeros(6),loss='soft_l1',f_scale=.037,max_nfev=42)
  R=R@Rotation.from_rotvec(x.x[:3]).as_matrix().T;C+=x.x[3:]
  print(k,'anchor quantiles',np.round(np.quantile(x.fun,[.5,.84,.96]),4),flush=True)
 q=(p-C)@R.T
 extras=[i for i,(n,_) in enumerate(catalog[k]['slots']) if any(r in n.lower() for r in ('interface','native','adapter'))]
 ad=np.isin(m,extras)
 ext=q[f[ad].ravel()]
 print('    ',k,'adapters',extras, np.round([ext.min(0),ext.max(0)],2).tolist() if len(ext) else np.round(q.min(0),2).tolist(),flush=True)
 result[k]=dict(R=R.tolist(),C=C.tolist(),connectors=extras,source=catalog[k]['path'])
 full.paste(plot(k,q,f,ad),((idx%3)*560,idx//3*261))
(w/'frames.json').write_text(json.dumps(result,indent=2))
full.save(w/'donors.png')
