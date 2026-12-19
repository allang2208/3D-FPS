from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from pairs import *
from mathutils import Vector
d=np.load(out/'take.npz');p=d['p'];m=d['m']
def tree(n,mat):
    V,F=part(n);return mk(transform(V,mat),F)
def gap(y,group,env):
    ind=np.where(weights[:,group].sum(1)>.3)[0]
    ds,ix,proj=min((q[3],i,np.array(q[0])) for i in ind for q in [env.find_nearest(Vector(y[i]))])
    return ds,ix,proj-y[ix]
if __name__=='__main__':
 for t in [0,1,2,3,4,66,67,68,69,70,71,72,73,74]:
    T=tree('Display',m[t,0]);u=tree('Shell',m[t,3 if t<6 else 4])
    lh=mk(p[t],left);rh=mk(p[t],right)
    if t==0:
        print('right to display',[(i,round(gap(p[t],[i],T)[0],3),gap(p[t],[i],T)[2].round(3)) for i in [28,39,40,43,44,46,47,48,50,51]])
    print(t,'lr',len(lh.overlap(rh)),len(lh.overlap(T)),len(lh.overlap(u)),'contact',[(i,round(gap(p[t],[i],u)[0],2)) for i in [2,10,14,18,22,24,25]])
