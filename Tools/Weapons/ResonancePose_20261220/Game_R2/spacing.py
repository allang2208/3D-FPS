from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from seat import *
def show(n,k,path,sel):
    h=Hand(n,k);areas=h.faces()
    info=np.array([names[j].split('_')[0] for j in areas])
    for i in sel:
        T=path[i];p=h.skin(T)
        A=tree(p,h.f)
        hits=[(a,b) for a,b in A.overlap(A) if a<b and info[a]!=info[b] and 'hand' not in (info[a],info[b]) and not set(h.f[a])&set(h.f[b])]
        if hits:
            pairs=np.array(hits)
            pts=p[h.f[pairs.ravel()]].reshape(-1,3);print(n,k,i,len(hits),pts.mean(0).round(2),pts.ptp(0).round(2) if hasattr(pts,'ptp') else np.ptp(pts,0).round(2),sorted(set('/'.join([names[areas[a]],names[areas[b]]]) for a,b in hits)),flush=True)
for n in ['m870_0']:
    path=np.load(tmp/(n+'_smooth.npy'))
    for k in ['skin','gloves']:show(n,k,path,range(8))
