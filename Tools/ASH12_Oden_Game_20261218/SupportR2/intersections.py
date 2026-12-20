"""Triangle BVH against independent hardware and hand/glove surfaces in rear-sight space."""
from pathlib import Path
import numpy as np,json,collections
from mathutils.bvhtree import BVHTree
d=Path(__file__).resolve().parents[3]/'Work/ASH12_Oden_Game_20261218/SupportR2/Contact'
names=json.loads((d/'names.json').read_text())
def bvh(x):
    return BVHTree.FromPolygons(x.reshape(-1,3).tolist(),np.arange(x.size//3).reshape(-1,3).tolist(),all_triangles=True,epsilon=0.)
report={}
for p in sorted(d.glob('*.npz')):
    a=np.load(p);hw=bvh(a['hardware'])
    rec=report[p.stem]={}
    for k in ['skin','gloves']:
        t=a[k]
        ids=np.array(sorted(set(i for i,_ in bvh(t).overlap(hw))),dtype='i')
        hits=collections.Counter(names[i] for i in a[k+'_labels'][ids])
        rec[k]=dict(count=len(ids),contacts=hits)
        if len(ids):rec[k]['center_cm']=t[ids].mean((0,1)).round(2).tolist()
    print(p.stem,rec['skin']['count'],rec['gloves']['count'],rec['skin']['contacts'],flush=True)
(d/'intersections.json').write_text(json.dumps(report,indent=2),'utf8')
