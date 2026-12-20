"""Relieve the left anterior yoke and the gold edge at the point of palm support."""
import numpy as np,os
from pathlib import Path
r=Path(os.environ['SW_DIR'])/'Study'
D=dict(np.load(r/'more.npz'))
bones=np.load(r/'poses.npz')['names'].tolist()
for i in range(26,37):
 for j,m in [(1,.007),(2,.014),(3,.006)]:
  D['SW_KnockdownProne'][i,bones.index('Mantle_'+str(j)),:3,3]+=m*np.array([.06,-1.,-.13])*np.sin((i-26)*np.pi/10.)**2
from scipy.spatial.transform import Rotation
for f in range(42,57):
 w=np.sin((f-42)*np.pi/14.)**2
 for j,k in [(5,.18),(6,.66),(7,1.),(8,.81),(9,.43)]:
  D['SW_Knockdown'][f,bones.index('RightFold%d_0'%j),:3,3]+=w*k*np.array([-.0037,.0027,-.0065])
rest=np.load(r/'poses.npz')['rest']
for i in range(15,28):
 u=np.sin((i-15)*np.pi/12)**2
 g=D['SW_GetUp'][i]
 j=bones.index('mixamorig:LeftLeg')
 P=(g[j]@rest[j])[:3,3];Q=(g[j+1]@rest[j+1])[:3,3]
 axis=np.cross(Q-P,[0.,0.,1.]);axis/=np.linalg.norm(axis)
 A=Rotation.from_rotvec(axis*u*.045).as_matrix()
 g[j:j+4,:3,3]=P+(g[j:j+4,:3,3]-P)@A.T
 g[j:j+4,:3,:3]=A@g[j:j+4,:3,:3]
np.savez(r/'final.npz',**D)
