"""Constrained refinement of the right ring crease through inspection."""
from motion import *
from scipy.optimize import minimize
k='56a5bcfd1c23'
a=Mesh(k)
v=View(a,True)
verts=v.weld[v.t[8847]]
assert v.dom[v.t[8847,0]]=='ring_01_r'
near=np.unique(v.weld[v.t[np.isin(v.weld[v.t],verts).any(1)]])
local=np.flatnonzero(np.isin(v.weld[v.t],near).any(1))
u,t=np.unique(v.t[local],return_inverse=True)
t=t.reshape(-1,3)
w,wi=np.unique(v.weld[u],return_inverse=True);lt=wi[t]
support=np.isin(lt,np.flatnonzero(np.isin(w,verts))).any(1)
mapid=np.full(len(v.p),len(verts))
mapid[verts]=np.arange(len(verts))
acc=[(v.p[u],np.broadcast_to(np.eye(3),(len(u),3,3)))]
for f in sorted((W/'poses').glob('A_M4A1*.json')):
    for row in load(f)['frames'].values():
        p,_,_=v.deform(row);acc.append((p[u],v.linear[u]))
X=np.array([p for p,r in acc]);A=np.array([r for p,r in acc])
def dot(x):
    Y=X+np.einsum('mvij,vj->mvi',A,np.vstack([x.reshape(-1,3),np.zeros(3)])[mapid[v.weld[u]]])
    g=np.cross(Y[:,t[:,1]]-Y[:,t[:,0]],Y[:,t[:,2]]-Y[:,t[:,0]])
    n=np.zeros((len(Y),len(w),3))
    for j in lt.T:np.add.at(n,(slice(None),j),g)
    return (unit(g[:,support])*unit(unit(n)[:,lt[support]].mean(2))).sum(2).ravel()
z=np.zeros(3*len(verts));base=dot(z)
res=minimize(lambda x:x@x,z,jac=lambda x:2*x,method='SLSQP',bounds=[(-.03,.03)]*len(z),constraints={'type':'ineq','fun':lambda x:dot(x)-np.clip(base,.018,.03)},options={'ftol':1.e-10,'maxiter':36})
print(base.min(),dot(res.x).min(),res.message,np.linalg.norm(res.x))
if dot(res.x).min()>.001:
    f=W/'slivers'/(k+'.npy')
    np.save(f,np.load(f)+np.vstack([res.x.reshape(-1,3),np.zeros(3)])[mapid[v.weld]])
