"""Cache Blender skin transforms, joint weights and editable UE-local motion."""
from surface import *
from scipy.spatial import cKDTree
flip=np.diag([1.,-1.,1.,1.])
def process(role,tag):
 g=make(role)
 np.save(job/(role+'.npy'),g)
 step=np.linalg.inv(g[:,np.maximum(0,parents)])@g
 step[:,0]=g[:,0]
 sc=np.linalg.norm(step[...,:3,:3],axis=2)
 q=R.from_matrix((step[...,:3,:3]/sc[...,None,:]).reshape(-1,3,3)).as_quat().reshape(*step.shape[:2],4)
 q[1:]*=np.cumprod(np.where(np.sum(q[1:]*q[:-1],axis=2)<0,-1.,1.),axis=0)[:,:,None]
 np.savez_compressed(job/(role+'_local.npz'),names=names,keys=np.concatenate((step[...,:3,3],q,sc),axis=-1).astype('f'),seconds=times)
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
 np.savez_compressed(job/(tag+'_shapes.npz'),names=np.array(shapes)[valid],deltas=moves.astype('f'),curves=curves[:,valid].astype('f'))
 sk=flip@(g@np.linalg.inv(bind))@flip
 sk[...,:3,3]*=.01
 vis=visibility(role)
 cam=camera(source(role))
 np.savez(job/(role+'_edit.npz'),skin=sk.astype('f'),names=names,camera=cam,vis=vis)
 print(tag,valid.sum(),len(g),flush=True)
if __name__=='__main__':
 for role,tag in zip(keys,['Jason','Kaitlin']):process(role,tag)
