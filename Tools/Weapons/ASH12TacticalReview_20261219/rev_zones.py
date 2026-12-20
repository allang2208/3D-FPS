from common import *
from profiles import runs
for i,s in [(1,1),(1,-1),(2,1)]:
    D=np.load(w/f'RailRevision/d{i}_{s}.npz');Y=D['Y'];Z=D['Z'];X=D['x']
    ranges=[(18,84),(24,84),(32,82),(44,78)] if i==1 else [(7,74),(18,76),(33,76),(100,181),(97,173),(111,171)]
    for l,h in ranges:
        mid=X[:,(Y>=l)&(Y<=h)]
        peak=28 if i==1 and s==1 else 27.3 if i==1 else 27.548 if l<90 else 28.886
        valid=(mid.min(1)>peak-.06)&(mid.max(1)<peak+.1)
        print(i,s,l,h,'flat',runs(valid,Z),'broad',runs((mid.max(1)-mid.min(1)<.25)&(mid.min(1)>25),Z))
    for y in ([19,25,35,48,55,65,78,82] if i==1 else [14,27,42,60,71,74,96,115,130,158,175]):
        col=X[:,np.argmin(abs(Y-y))]
        print(y,[(round(a,1),round(b,1),round(float(col[np.argmin(abs(Z-(a+b)*.5))]),3)) for a,b in runs((abs(np.gradient(col))<.0003)&(col>25),Z) if b-a>2.5])
