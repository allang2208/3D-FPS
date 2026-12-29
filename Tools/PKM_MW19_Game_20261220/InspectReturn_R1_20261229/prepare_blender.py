"""Rehearsal of the saved PKM UE keys with the bare Jason skin and current clearance algorithm."""
from native_take import *
from scipy.spatial import cKDTree
flip=np.diag([1.,-1.,1.,1.])
variants=['inspect','returned' if (work/'returned.bin').exists() else 'return']
g1,g2=[projected(pose(read(n))) for n in variants]
g=np.concatenate((g1,g2))
tag='Jason'
bank=np.load(skin.out/(tag+'_morphs.npz'))
positions=np.array(body(tag)[0])
dist,indices=cKDTree(bank['pts']).query(positions)
if dist.max()>.001:raise ValueError('Incorrect skin for '+tag)
shapes=[key for key in bank.files if key!='pts']
curves=[]
for pose in g:
 weights={**skin.curves(pose,'l',shapes),**skin.curves(pose,'r',shapes)}
 curves.append([weights.get(key,0.) for key in shapes])
curves=np.array(curves);valid=curves.max(axis=0)>.001
moves=np.stack([bank[key][indices] for j,key in enumerate(shapes) if valid[j]])
np.savez_compressed(work/(tag+'_shapes.npz'),names=np.array(shapes)[valid],deltas=moves.astype('f'),curves=curves[:,valid].astype('f'))
for label,x in [('previous',g1),('current',g2)]:
 sk=flip@(x@np.linalg.inv(bind))@flip
 sk[...,:3,3]*=.01
 vis=np.broadcast_to([1,1,0],(343,3))
 np.savez(work/(label+'_edit.npz'),skin=sk.astype('f'),names=names,camera=camera(native_track()[0]),vis=vis)
