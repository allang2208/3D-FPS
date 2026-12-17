from shape import *
def refine():
 idx=np.array([0,4,7,9,13,17,367,370,374,377,379,381,383,386,389])
 pp=np.load(V/'fit.npy')[idx]
 source=np.load(V/'keys.npy')
 extra=np.array([0,1,2,3,12,13,14])
 scale1=T([[.19,.13,.13],[1.6,2.,1.9],[1.,1.,1.],[.7,.8,.9],[6.,6.,5.],[4.,4.,5.],[3.,3.,3.]])
 part=[]
 for f,p in zip(idx,pp):
  v=skin(p)
  mv=(v-p[26,:3,3])@p[26,:3,:3]
  ids=np.where((md(mv)<.54)|(dist(v)<.41))[0]
  edges=tri[np.isin(tri,ids).any(1)]
  env=np.vstack([weights[ids],weights[edges].mean(1),.5*(weights[edges[:,0]]+weights[edges[:,1]])])
  part.append(T(env))
 def run(l,p):
  m=part[l]
  b=T(p[26,:3,3]);r=T(p[26,:3,:3])
  def loss(a):
   raw=T(a.reshape(-1,3)).requires_grad_(True)
   x=t.zeros(21,3).index_add(0,t.tensor(extra),raw*scale1)
   q,w=fk(x,geom(p));v=skinning(q,w,m)
   d1=mag((v-b)@r);d2=sdf(v)
   weight=raw.square().sum()+48*t.relu(.135-d1).square().sum()+25*t.relu(.075-d2).square().sum()
   weight.backward()
   return weight.item(),raw.grad.numpy().ravel()
  res=minimize(loss,np.zeros((len(extra)*3,)),method='L-BFGS-B',jac=True,options={'maxiter':27})
  delta=np.zeros_like(X);delta[extra]=res.x.reshape(-1,3)*scale1.numpy()
  return delta
 for i in [0,2,4,5,7,9,11,13]:
  y=run(i,pp[i]);print(idx[i]*.5,y[[0,1,12,13]].round(3).tolist(),flush=True)
if __name__=='__main__':refine()
