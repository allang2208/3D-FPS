"""Constrained fit on a continuous gusset, front & back shoulder returns, and first six bell rows."""
from ease import read, cost, r, minimize, np, os
from scipy.spatial import cKDTree
def fit(side):
 d,X,W,F,E,L,rows,rep=read(side)
 regdata=np.load(r/'surface.npz');rig=np.load(r/'rig.npz');names=rig['names'].tolist()
 labels=regdata['labels'];weights=regdata['weights'];ids=regdata['indices']
 target=6 if side=='Left' else 8
 K=180;last=6;num=K*(last+1)
 mask=labels==target
 ids=ids[mask][:num];base=weights[mask][:num]
 xb=regdata['xyz'][mask][:num]
 ns=[side+'Fold%d_%d'%(i,k) for i in (0,1) for k in (0,1)]
 group=[names.index(k) for k in ns]
 wb=np.column_stack([(base*(ids==j)).sum(axis=1) for j in group])
 # First ring is a single set of degrees of freedom in all three pieces.
 seam=np.flatnonzero(rows==0)
 distance,index=cKDTree(xb[:K]).query(X[seam])
 if distance.max()>1.e-6:raise ValueError(side+' seam mismatch')
 active=np.ones(num,dtype=bool);active[index]=False
 idmap=np.zeros(num,dtype=np.int32);idmap[index]=seam;idmap[active]=np.arange(len(X),len(X)+active.sum())
 D=np.load(r/'faces.npz')[str(regdata['parts'][target])]
 Q=idmap[D[D.max(axis=1)<num]]
 G=np.unique(np.sort(np.vstack([Q[:,:2],Q[:,1:],Q[:,[0,2]]]),axis=1),axis=0)
 nodes=np.r_[X,xb[active]];Fs=np.r_[F,Q];Es=np.r_[E,G]
 lengths=np.linalg.norm(nodes[Es[:,0]]-nodes[Es[:,1]],axis=1)
 w=np.r_[W,wb[active]]
 # Keep the zero-th row under its original two hinge drivers. Relax the attachment
 # gradient on either side of the seam, never use an extra influence.
 local=np.ones_like(w,dtype=bool)
 shared=np.unique(np.r_[seam,idmap[:K]])
 local[shared,2:]=False
 local[idmap[-K:]]=False
 reg=np.r_[.057+.31*(rows/19.)**6,np.full(active.sum(),.28)][:,None]
 reg[shared]=.32
 allclips=dict(np.load(r/'source.npz'));allclips.update(dict(np.load(r/'reactions.npz')))
 labels=[];poses=[]
 for key,seq in allclips.items():
  if key=='SW_Cast01':keyframes=[0,15,28,37,45,53,59,65,71,74,77,80,82,84,87,91,95,101,107,115,123,130,142,154,168]
  elif key in ('SW_Knockdown','SW_KnockdownProne'):keyframes=[16,21,26,30,40,53,66]
  elif key in ('SW_GetUp','SW_ProneGetUp'):keyframes=[10,20,30,39,55]
  elif key=='SW_Death':keyframes=[38,59,74,82,105,144]
  else:keyframes=[len(seq)//2]
  for i in keyframes:
   poses.append(seq[i]);labels.append((key,i))
 P=np.array(poses)
 idx=[names.index(k) for k in d['ns']]
 def xyz(p,x):return np.einsum('fkjc,ic->fikj',p,np.c_[x,np.ones(len(x))],optimize=True)
 XYZ=np.ascontiguousarray(np.concatenate((xyz(P[:,idx,:3],X),xyz(P[:,group,:3],xb[active])),axis=1))
 fitted=np.einsum('fikc,ik->fic',XYZ,w)
 tri=fitted[:,Fs];nn=np.cross(tri[:,:,1]-tri[:,:,0],tri[:,:,2]-tri[:,:,0])
 ref=np.ascontiguousarray(nn/(np.sum(nn*nn,axis=2,keepdims=True)+1.e-18))
 z=w.copy();z[:len(X)][rows>0]=np.load(r/(side+'_weight.npy'))[np.unique(rep,return_index=True)[1]][rows>0]
 z[~local]=w[~local];di=1./lengths
 def objective(y):
  z[local]=y;den=z.sum(1,keepdims=True)+1.e-14;current=z/den
  val,grad=cost(current,XYZ,Es,di,Fs,ref)
  dif=current-w;grad+=reg*dif
  gg=(grad-(grad*current).sum(1,keepdims=True))/den
  return val+.5*np.sum(reg*dif*dif),gg[local]
 opt=minimize(objective,z[local],jac=True,method='L-BFGS-B',bounds=[(0.,1.)]*local.sum(),options={'maxiter':265,'maxcor':16,'ftol':2.e-9})
 objective(opt.x);z=z/np.maximum(z.sum(axis=1,keepdims=True),1.e-10)
 z[idmap[-K:]]=w[idmap[-K:]]
 np.savez(r/(side+'_joint.npz'),seam=z[:len(X)][rep],bell=z[idmap])
 out=np.einsum('fikc,ik->fic',XYZ,z)
 for title,edges in [('underarm',E[:len(d['E0'])]),('insert',E[len(d['E0']):]),('bell',G)]:
  i,j=edges.T
  ratio=np.linalg.norm(out[:,i]-out[:,j],axis=2)/np.linalg.norm(nodes[i]-nodes[j],axis=1)
  print(side,title,'99%',round(np.percentile(ratio,99,axis=1).max(),3),'peak',round(ratio.max(),3),labels[ratio.max(axis=1).argmax()],flush=True)
if __name__=='__main__':
 import concurrent.futures
 with concurrent.futures.ProcessPoolExecutor(2) as pool:list(pool.map(fit,['Left','Right']))
