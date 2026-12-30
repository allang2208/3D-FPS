"""Report only, without welding or modifying any asset. Topology metrics are in bind space."""
from pathlib import Path
import json,os,csv
import numpy as np
project=Path(__file__).resolve().parents[4]
out=Path(os.getenv('FPSGAME_DATA',(project/'Content').resolve().parent))/'ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230'
read=json.loads((out/'assets.json').read_bytes())['meshes']
rows=[]
all_stats={}
def measure(name,mat,sel):
    n=int(sel.sum())
    area=areas[sel]
    return dict(mesh=name,material=mat,tri=n,area_cm2=round(float(area.sum()),2),
                median_area_cm2=round(float(np.median(area)),6),
                tiny_lt_1mm2=int((area<.01).sum()),zero_area=int((area<1e-8).sum()),
                aspect_over_30=int((ratio[sel]>30).sum()))
for p in sorted((out/'geometry').glob('*.f')):
    name=p.stem
    meta=next(v for k,v in read.items() if k.endswith('/'+name))
    points=np.fromfile(p,dtype='<f4').astype(float).reshape(-1,3)
    tri=np.fromfile(p.with_suffix('.i'),dtype='<i4').reshape(-1,3)
    x,y,z=points[tri].transpose((1,0,2))
    normals=np.cross(y-x,z-x)
    areas=np.linalg.norm(normals,axis=1)/2
    edges=np.stack([y-x,z-y,x-z])
    largest=np.max(np.sum(edges**2,axis=2),axis=0)
    ratio=largest/np.maximum(2*areas,1e-12)
    s=measure(name,'all',np.ones(len(tri),dtype=bool))
    print(name, s['tri'],s['median_area_cm2'],s['tiny_lt_1mm2'],s['zero_area'],s['aspect_over_30'])
    _,inv=np.unique(points,axis=0,return_inverse=True)
    v=inv.reshape(-1)[tri]
    _,first,which=np.unique(np.sort(v,axis=1),axis=0,return_index=True,return_inverse=True)
    reference=first[which.reshape(-1)]
    overlaps=(reference!=np.arange(len(tri)))&(areas>1e-8)
    same=((normals*normals[reference]).sum(axis=1)>0)&overlaps
    stats=dict(s,positions=len(points),unique_positions=int(inv.max())+1,
               coincident_faces=len(tri)-len(first),nondegenerate_overlap=int(overlaps.sum()),
               same_winding_overlap=int(same.sum()),exactly_zero=int((areas==0).sum()))
    all_stats[name]=stats
    rows.append(s)
    if p.with_suffix('.slot').is_file():
        slots=np.fromfile(p.with_suffix('.slot'),dtype='<i4')
        if name in ('SK_CandleHusk','SK_LanternHusk'):
            centers=(x+y+z)/3
            small=(slots==3)&(areas<.01)
            stats['skin_small_lower']=int((small&(centers[:,2]<55)).sum())
            side=centers[small&(centers[:,2]>=55)]
            stats['skin_small_lateral']=len(side)
            stats['skin_lateral_abs_centers_cm']=[np.abs(side).min(0).round(2).tolist(),np.abs(side).max(0).round(2).tolist()]
        for slot in np.unique(slots):
            key=meta['materials'][slot] if 0<=slot<len(meta['materials']) else None
            rows.append(measure(name,str(slot)+' '+str(key).split('/')[-1],slots==slot))
(out/'density.json').write_text(json.dumps(all_stats,indent=2),encoding='utf8')
if rows:
    with (out/'density.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys()));w.writeheader();w.writerows(rows)
