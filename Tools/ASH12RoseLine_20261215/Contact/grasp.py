from surface import *
from surface import field,grid0,step
SUR2=t.tensor(field)[None,None];SZ2=T(field.shape)-1;LO2=T(grid0)
def mag(v):
 g=(v-LO2)/step
 mask=t.minimum(g.clamp(min=0),SZ2)
 uv=(mask/SZ2*2-1).flip(-1).float()
 return t.nn.functional.grid_sample(SUR2,uv.view(1,1,1,-1,3),padding_mode='border',align_corners=True).view(v.shape[:-1])+(g-mask).norm(dim=-1)*step
def ind(j):return active.index(j)+1
def start():
 x=np.zeros((21,3))
 x[0]=[-4.32,3.65,1.3]
 x[1]=[-1.,-3.,1.]
 for j in (10,13,19,22):
  x[ind(j):ind(j)+3,2]=[55,35,15]
 return x
def summary(p):
 v=skin(p);d=md(v)
 print('surface',info(p),sum(d<0))
 for j in range(10,25):
  s=lab==j;q=v[s]
  print(names[j],p[j,:3,3].round(1),round(d[s].min(),2),q[np.argmin(d[s])].round(2))
 print('palm',v[d.argmin()].round(2),names[lab[d.argmin()]])
if __name__=='__main__':
 x=start()
 summary(numpy_fk(x,local[36]))
