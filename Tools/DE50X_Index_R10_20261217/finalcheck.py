"""Triangle contact sets, including non-neighbouring same-hand faces."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from pairs6 import *
start=time.time()
args=sys.argv[sys.argv.index('--')+1:];label=args[0]
folder=out/label
p=np.load(folder/'evaluated.npy','r')
m=np.load(folder/'motion.npz' if label=='idle' else out/(label+'.npz'))['m']
a,b=int(args[1]),int(args[2])
p=p[a:b];m=m[a:b]
paircounts=[]
mask=np.zeros((len(p),p.shape[1]),np.uint8);rows=[]
atlas=[part(k) for k in ['Display','Crown','Accent','Shell','Shell']]
for f in range(len(p)):
    coords=p[f].tolist()
    l=BV.FromPolygons(coords,left.tolist(),all_triangles=True)
    r=BV.FromPolygons(coords,right.tolist(),all_triangles=True)
    row=[]
    def tag(h,T,bit):
        if h:mask[f,T[np.array(h)[:,0]].ravel()]|=1<<bit
    hits=l.overlap(r)
    row.append(len(hits))
    tag(hits,left,0);tag([(b,a) for a,b in hits],right,0)
    for b,T,gn in ((l,left,lgn),(r,right,rgn)):
        same=selfhits(b,T,gn)
        row.append(len(same))
        if same:mask[f,T[np.array(same).ravel()].ravel()]|=2
    plate_a=None;both=0
    for j,(pts,index) in enumerate(atlas):
        q=m[f,j];world=transform(pts,q)
        if world[:,2].max()<p[f,:,2].min():row.extend([0,0]);continue
        tree=mk(world,index)
        if j==3:plate_a=tree
        elif j==4 and plate_a is not None:both=len(tree.overlap(plate_a))
        for t,T in ((l,left),(r,right)):
            h=t.overlap(tree)
            row.append(len(h));tag(h,T,2+j)
    paircounts.append(both)
    rows.append(row)
    if f%50==0:print(f,row,round(time.time()-start,2),flush=True)
np.savez(folder/('triangle_%04d.npz'%a),mask=mask,hits=np.array(rows),paircounts=paircounts)
print('A-B',int(np.sum(np.array(paircounts)>0)),max(paircounts))
h=np.array(rows)
print('RESULT',label,'max',h.max(0),'frames',np.sum(h>0,axis=0),'seconds',time.time()-start,flush=True)
