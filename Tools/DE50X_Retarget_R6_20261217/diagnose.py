from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from pairs6 import *
label=sys.argv[sys.argv.index('--')+1]
d=np.load(out/(label+'.npz'))
for f in [0,51,106,180,230,263]:
    p=d['p'][f];m=d['m'][f]
    a=mk(p,left);b=mk(p,right)
    for s,e,T,gname,k in [(a,b,left,lgn,-1)]+[(hand,mk(transform(part(n)[0],m[j]),part(n)[1]),ts,g,j) for j,n in [(0,'Display'),(3,'Shell'),(4,'Shell')] for hand,ts,g in ((a,left,lgn),(b,right,rgn))]:
        hits=s.overlap(e)
        if not hits:continue
        group=Counter(gname[i] for i,j in hits)
        pts=transform(p,np.linalg.inv(m[max(0,k)]))
        print(f,k,'L' if s==a else 'R',[(q,count,pts[T[[i for i,j in hits if gname[i]==q]]].mean((0,1)).round(2).tolist()) for q,count in group.most_common(4)])
