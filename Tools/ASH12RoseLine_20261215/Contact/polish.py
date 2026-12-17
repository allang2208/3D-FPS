from shape import *
# Shape fingertips around the visible corners, supporting the pads instead of a flat palm.
origin=np.linalg.inv(data[36,26])@fkf(corrected(18),data[36])
targetPad=T([[-.9,8.97,-4.48],[.12,9.75,-6.6],[3.34,-1.56,-6.81],[-.95,10.06,-9.1],[-2.74,7.38,-12.5]])
def find():
 ids=np.arange(len(lab))
 w=T(weights);K=[12,15,18,21,24]
 fat=np.where((lab==16)|(lab==17)|(lab==18)|(lab==27))[0]
 faces=tri[np.isin(tri,fat).all(1)][::2]
 w1=T(weights[faces].mean(1))
 scale2=scale.copy();scale2[0]=[.14,.14,.13];scale2[1]=[1.3,1.3,1.3];scale2[2:6]=.45
 for j in (10,13,19,22):
  i=ind(j);scale2[i]=[2.,1.1,4.2];scale2[i+1]=[.6,1,9.];scale2[i+2]=[.9,1.,12.]
 scale2[12]=[4,5,5];scale2[13]=[9,12,12];scale2[14]=[9,10,18]
 def loss(a):
  raw=T(a.reshape(-1,3)).requires_grad_(True)
  q,b=fk(raw*T(scale2),geom(origin))
  v=skinning(q,b,w)
  d=mag(v);d1=mag(skinning(q,b,w1))
  pads=t.stack([v[lab==j].mean(0) for j in K])
  proximity=sum((d[(lab>=j-1)&(lab<=j)].min()-.086)**2 for j in K)
  pos=5.*(pads-targetPad).square().sum()
  loss=pos+55*proximity+180*t.relu(.097-d).square().sum()+54*t.relu(.081-d1).square().sum()+raw.square().sum()*.28
  loss.backward()
  return loss.item(),raw.grad.numpy().ravel()
 res=minimize(loss,np.zeros_like(X).ravel(),method='L-BFGS-B',jac=True,bounds=[(-2.8,2.8)]*X.size,options={'maxiter':115,'ftol':1.e-7})
 y=res.x.reshape(-1,3)*scale2
 np.save(V/'tune.npy',y)
 print(y.round(2));summary(fkf(y,origin))
if __name__=='__main__':find()
