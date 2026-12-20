"""Relax the elbow crease during fall and recovery while maintaining surface and floor contact."""
from tailor_cast import *
from scipy.spatial.transform import Rotation
src_np=np.load(Path(os.environ['SW_V7'])/'Study/reactions.npz')
def fall(name,left):
 base=src_np[name].astype('d')
 side='Left' if left else 'Right'
 meta=prepare(side)
 hs=meta[0];H=rest[hs,:3,3];N=len(base);back=name.startswith('SW_Knockdown')
 activation=np.clip((np.abs(base[:,0,2,1])-.44)/.49,0,1)
 activation*=activation*(3-2*activation)
 mats=base[:,hs].copy()
 for f,G in enumerate(mats):
  u=activation[f]
  if u<.00001:continue
  A=G[:,:3,:3];pos=(A@H[:,:,None])[:,:,0]+G[:,:3,3]
  # Spread abrupt changes in forearm roll over the neighboring stations. The
  # hanging points travel on an arc with the original cloth length as upper bound.
  ang=Rotation.from_matrix(A[0].T@A).as_rotvec()
  smooth=gaussian_filter1d(ang.reshape(10,2,3),1.37 if left else .91,axis=0,mode='nearest').reshape(20,3)
  Q=A[0]@Rotation.from_rotvec(ang+u*(smooth-ang)).as_matrix()
  for j in range(3,20,2):
   d=pos[j]-pos[j-2]
   maxe=1.19*np.linalg.norm(H[j]-H[j-2])
   if np.linalg.norm(d)>maxe:pos[j]-=u*d*(1-maxe/np.linalg.norm(d))
  G[:,:3,:3]=Q;G[:,:3,3]=pos-(Q@H[:,:,None])[:,:,0]
 base[:,hs]=mats
 F=sorted(set([0,N-1]+[k for k in range(0,N,4) if activation[k]>.001]+[k for k in range(0,N,5) if activation[k]==0]+([24,25,26,27,28] if name=='SW_KnockdownProne' else [])))
 d=[]
 for f in F:
  if activation[f]<.001:d.append(np.zeros((20,3)));continue
  d.append(solve(base[f],meta))
 delta=gaussian_filter1d(CubicSpline(F,d)(np.arange(N)),.85,axis=0,mode='nearest')*activation[:,None,None]
 base[:,:,:3,3][:,hs]+=delta
 # Static friction at the lowest cloth layers. Do not lift the palms to clear the cloth.
 zone=np.isin(I[:,0],hs)
 q=np.flatnonzero(zone)
 W0=W[q];J=I[q];C=np.array([(W0*(J==j)).sum(axis=1) for j in hs]).T
 for f in range(N):
  if activation[f]==0:continue
  g=base[f]
  z=skin(g,q)[:,2];near=z<.008
  if not near.any():continue
  A=C[near];h=z[near]
  for _ in range(6):
   err=np.maximum(.004-h,0.)
   change=np.max((err/np.maximum(.1,(A*A).sum(axis=1)))[:,None]*A,axis=0)
   g[hs,2,3]+=change;h+=A@change
 print('SLEEVE',name,side,flush=True)
 return base
def main():
 data=dict(np.load(r/'reactions.npz'))
 for left,n,k in [(True,'SW_KnockdownProne','SW_ProneGetUp'),(False,'SW_Knockdown','SW_GetUp')]:
  data[n]=fall(n,left);data[k]=fall(k,left)
  data[k][0]=data[n][-1]
 np.savez(r/'more.npz',**data)
if __name__=='__main__':main()
