"""Redistribute local sleeve motion in the other loop / reaction clips.
Retain all body channels and only inject deltas at the upper sleeve stations."""
from bias import *
import json
scan=json.loads((r/'sweep.json').read_text())
def fit_more(side):
 st=model(side);h=st[0]
 side_id=['21','23'] if side=='Left' else ['22','24']
 poses=dict(np.load(r/'source.npz'));deltas={}
 for name,data in scan.items():
  if name in ['SW_Idle','SW_Cast01']:continue
  src=poses[name];N=len(src)-1
  strength=np.array([max(data[str(i)]['strain'][j][2] for j in side_id) for i in range(N+1)])
  if max(strength)<1.173:continue
  loop=name in ('SW_Hover','SW_Dizzy')
  F=np.unique(np.r_[np.arange(0,N,6),N,np.argmax(strength)])
  w=gaussian_filter1d(strength,2.6,mode='nearest')
  w=np.clip((w-1.122)/.065,0.,1.)
  if loop:w[:]=1.
  else:
   w*=np.clip(np.minimum(np.arange(N+1),np.arange(N,-1,-1))/9.,0.,1.)
  # Suppress correction on a pinned endpoint and preserve explicit shared frames.
  z=np.stack([solve(src[i],st) if w[i]>.015 else np.zeros((4,6)) for i in F])
  if loop:z[-1]=z[0]
  z=CubicSpline(F,z,bc_type='periodic' if loop else 'natural')(np.arange(N+1))
  z=gaussian_filter1d(z,1.9,axis=0,mode='wrap' if loop else 'nearest')
  z*=w[:,None,None]
  if loop:z[-1]=z[0]
  if name=='SW_Dizzy':
   taper=np.minimum(np.arange(N+1),np.arange(N,-1,-1))
   z*=np.clip(taper/12.,0.,1.)[:,None,None]
  result=src[:,h].copy()
  for j,k in enumerate(h):
   old=result[:,j,:3,:3].copy()
   Q=Rotation.from_rotvec(z[:,j,3:]).as_matrix()@old
   result[:,j,:3,3]+=z[:,j,:3]+(old-Q)@bind[k,:3,3]
   result[:,j,:3,:3]=Q
  deltas[name]=result
  print('Fitted',side,name,flush=True)
 return h,deltas
if __name__=='__main__':
 poses=dict(np.load(r/'source.npz'));result={}
 with ProcessPoolExecutor(2) as pool:
  for h,deltas in pool.map(fit_more,['Left','Right']):
   for name,data in deltas.items():
    if name not in result:result[name]=poses[name].copy()
    result[name][:,h]=data
 np.savez(r/'extra.npz',**result)
