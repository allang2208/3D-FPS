"""Atlas and final display shell audit (artist-space only)."""
from pathlib import Path
import trimesh,json,pickle,sys
import numpy as np,shapely as sh
tool=Path(__file__).resolve().parent;root=tool.parents[2];wk=root/'Work'/tool.parent.name/tool.name
pack,ch,labels,pal,parts=pickle.load((wk/'uv.pkl').open('rb'))
results=dict(atlases={},groups={},objects={},total_triangles=0,objects_count=len(pack))
for ob in pack:
 tm=trimesh.Trimesh(ob['p'],ob['f'],process=False)
 results['objects'][ob['label']]=dict(closed=bool(tm.is_watertight),winding=bool(tm.is_winding_consistent),triangles=len(tm.faces),bind=ob['bone'],group=ob['part'])
 results['total_triangles']+=len(tm.faces)
 if not tm.is_watertight:print('Open part',ob['label'])
 assert not 'MAG' in ob['part']
for part in parts:
 obj=[o for o in pack if o['part']==part]
 results['groups'][part]=len(obj)
 assert obj
for a in range(1):
 selected=[o for o in pack if parts[o['part']]==a]
 tex=np.concatenate([o['packed'] for o in selected]).astype('d')*4096.
 charts=np.concatenate([o['ch'] for o in selected])
 order=np.argsort(charts)
 areas=np.abs(np.linalg.det(tex[:,1:]-tex[:,0:1]))*.5
 arr=sh.polygons(tex)
 islands=[];k=0
 for n in np.unique(charts,return_counts=True)[1]:
  idx=order[k:k+n];k+=n
  islands.append(sh.union_all(arr[idx]))
 overlaps=0;bad=0;minpad=1e5
 tree=sh.STRtree(islands)
 geom=np.array(islands)
 i,j=tree.query(geom,predicate='dwithin',distance=8)
 use=i<j
 i=i[use];j=j[use]
 dist=sh.distance(geom[i],geom[j])
 minpad=float(dist.min())
 qa,qb=i[dist==0],j[dist==0]
 if len(qa):
  inter=sh.area(sh.intersection(geom[qa],geom[qb]))
  overlaps=float(inter.sum());bad=int((inter>.02).sum())
 selfOverlap=float(areas.sum()-sh.area(geom).sum())
 summary=dict(charts=len(islands),faces=len(tex),min_area=float(areas.min()),coverage=round(float(areas.sum()/4096**2*100),3),padding_min_px=round(minpad,3),
   overlap_px=round(overlaps,5),internal_overlap_px=round(selfOverlap,5),overlapping_islands=bad,uv_range=[round(float(tex.min()),4),round(float(tex.max()),4)])
 print('ATLAS',a,summary,flush=True);results['atlases'][str(a)]=summary
(wk/'uv_audit.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf-8')
