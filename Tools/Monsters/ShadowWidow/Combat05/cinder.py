"""Rephrase the approved V11 shoulder and sleeve tracks for the short left-hand cast."""
import numpy as np,os
from pathlib import Path
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as R, Slerp
p=Path(os.environ['SW_V11'])/'Study'
a=np.load(p/'reactions.npz')['SW_Cast01'].astype(float)
idle=np.load(p/'source.npz')['SW_Idle'][-97:].astype(float)
rig=np.load(p/'rig.npz');B=rig['rest'].astype(float);parent=rig['parents']
f=np.arange(97)
clock=PchipInterpolator([0,9,22,29,37,42,57,74,90,96],[0,19,49,76,84,93,116,145,174,186])(f).clip(0.,186.)
def local(X):
 v=X@B
 return np.linalg.inv(np.concatenate((v,np.tile(np.eye(4),(len(v),1,1,1))),axis=1)[:,parent])@v
def smooth(x):
 z=np.clip(x,0,1);return z*z*(3-2*z)
def norm(x):
 return x/np.linalg.norm(x,axis=1,keepdims=True)
a=local(a);idle=local(idle)
out=np.tile(np.eye(4),(97,len(B),1,1))
for k,name in enumerate(rig['names']):
 # The right arm and trailing hem do not repeat the expansive ritual of the first spell.
 weight=.96 if 8<=k<=30 or 149<=k<=168 else .57 if 31<=k<=53 or 169<=k<=188 else .78
 if k==54:weight=.44
 mix=weight*smooth(f/10.)*smooth((96-f)/23.)
 q=Slerp(np.arange(len(a)),R.from_matrix(norm(a[:,k,:3,:3])))(clock)
 q0=R.from_matrix(norm(idle[:,k,:3,:3]))
 delta=(q0.inv()*q).as_rotvec()
 rot=(q0*R.from_rotvec(delta*mix[:,None])).as_matrix()
 scaled=PchipInterpolator(np.arange(len(a)),np.linalg.norm(a[:,k,:3,:3],axis=1),axis=0)(clock)
 scl0=np.linalg.norm(idle[:,k,:3,:3],axis=1)
 factor=scl0+(scaled-scl0)*mix[:,None]
 target=PchipInterpolator(np.arange(len(a)),a[:,k,:3,3],axis=0)(clock)
 out[:,k,:3,3]=idle[:,k,:3,3]+(target-idle[:,k,:3,3])*mix[:,None]
 out[:,k,:3,:3]=rot*factor[:,None,:]
def compose(k):
 if k in done:return
 if 0<=parent[k]<len(B):
  compose(parent[k]);out[:,k]=out[:,parent[k]]@out[:,k]
 done.add(k)
done=set()
for k in range(len(B)):compose(k)
np.savez_compressed(Path(os.environ['SW_DIR'])/'Study/reactions.npz',SW_Cinder04=out@np.linalg.inv(B))
