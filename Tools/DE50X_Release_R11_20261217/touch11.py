"""Triangle contact sets, including non-neighbouring same-hand faces."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from pairs6 import *
start=time.time()
args=sys.argv[sys.argv.index('--')+1:];label=args[0]
d=np.load(out/(label+'.npz'));p=d['p'];m=d['m']
if len(args)>3:p=np.load(out/label/'evaluated.npy','r')
lo,hi=map(int,args[1:3])
control=np.load(out/'lever.npz');flat=control['flat'];delta=control['delta']
lev=control['faces'];signal=control['track'] if label=='empty' or label in ('bridge','solved','volume') else np.zeros(len(p));tips=np.flatnonzero(weights[:,np.where(skin['names']=='thumb_03_r')[0][0]]>.45)
paircounts=[];gap=np.zeros(len(p));clear=np.zeros(len(p))
gap[:]=99;clear[:]=99;cross=[]
mask=np.zeros((len(p),p.shape[1]),np.uint8);rows=[]
atlas=[part(k) for k in ['Display','Crown','Accent','Shell','Shell']]
atlas[0]=(atlas[0][0],control['keep'])
rows=np.zeros((len(p),15),int)
for f in range(lo,hi):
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
    lever=transform(flat+signal[f]*delta,m[f,0]);sl=mk(lever,lev)
    for j,(pts,index) in enumerate(atlas):
        q=m[f,j];world=transform(pts,q)
        if world[:,2].max()<p[f,:,2].min():row.extend([0,0]);continue
        tree=mk(world,index)
        if j==1:cross.append(len(tree.overlap(sl)))
        if j==3:plate_a=tree
        elif j==4 and plate_a is not None:both=len(tree.overlap(plate_a))
        for t,T in ((l,left),(r,right)):
            h=t.overlap(tree)
            row.append(len(h));tag(h,T,2+j)
    for t,T in ((l,left),(r,right)):
        h=t.overlap(sl);row.append(len(h));tag(h,T,7)
    if 120<=f<=255:
        gap[f]=min(sl.find_nearest(coords[i])[3] for i in tips)
        clear[f]=min(r.find_nearest(tuple(pt))[3] for pt in lever)
    paircounts.append(both)
    rows[f]=row
    if f%50==0:print(f,row,round(time.time()-start,2),flush=True)
np.savez(out/(label+'_pairs.npz'),mask=mask,lever_crown=cross,gap=gap,clear=clear,hits=np.array(rows),paircounts=paircounts)
print('A-B',int(np.sum(np.array(paircounts)>0)),max(paircounts))
h=np.array(rows)
print('LEVER_CROWN',max(cross),'thumb',gap[185:222:4].round(3))
print('RESULT',label,'max',h.max(0),'frames',np.sum(h>0,axis=0),'seconds',time.time()-start,flush=True)
