from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from pairs import *
label=sys.argv[-1]
data=np.load(out/(label+'.npz'))
for frame in (0,1):
 p=data['p'][frame];m=data['m'][frame];l=mk(p,left);r=mk(p,right)
 for typ,h,T,gn,md in [('hand',l.overlap(r),left,lgn,np.eye(4)),('left',selfhits(l,left,lgn),left,lgn,np.eye(4)),('right',selfhits(r,right,rgn),right,rgn,np.eye(4))]+[(name, (l if j else r).overlap(mk(transform(*[part(name)[0],m[j]]),part(name)[1])),left if j else right,lgn if j else rgn,m[j]) for name,j in [('Display',0),('Shell',4)] if frame==1 or j==0]:
    if not h:continue
    q=Counter([gn[a] for a,b in h])
    for s,k in q.most_common(9):
        ix=T[[a for a,b in h if gn[a]==s]]
        v=transform(p[ix].mean(1),np.linalg.inv(md))
        print(frame,typ,s,k,v.mean(0).round(2),flush=True)
