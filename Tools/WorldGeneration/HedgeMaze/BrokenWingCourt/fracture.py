"""Constrained triangulation of an irregular casting. System Python + Shapely 2.1+. Input from Blender."""
import sys,json,shapely as sh, numpy as np
from pathlib import Path
path=Path(sys.argv[1])
points=json.loads(path.read_text())
poly=sh.make_valid(sh.Polygon(points))
regions=[]
for d in (.67,1.6,2.55,3.25,4.12,5.,6.6,8.4,10.,12.,14.,16.,18.,20.,22.,24.,26.,28.,30.,33.):
 if poly.is_empty:break
 interior=sh.segmentize(sh.simplify(poly.buffer(-(d-(old if regions else 0)),quad_segs=3),.09),1.25 if d<10 else 1.95)
 regions.append(sh.difference(poly,interior))
 poly=interior;old=d
if not poly.is_empty:regions.append(poly)
verts=list(points);mapping={tuple(p):i for i,p in enumerate(verts)}
faces=[];depth=[0.]*len(points)
edge=sh.Polygon(points).boundary
for reg in regions:
 for tri in sh.constrained_delaunay_triangles(reg).geoms:
  ids=[]
  for x,z in list(tri.exterior.coords)[:3]:
   if (x,z) not in mapping:
    mapping[x,z]=len(verts)
    verts.append([x,z])
    depth.append(edge.distance(sh.Point(x,z)))
   ids.append(mapping[x,z])
  if not tri.exterior.is_ccw:ids.reverse()
  faces.append(ids)
path.with_suffix('.cap').write_text(json.dumps([verts,faces,depth]))
