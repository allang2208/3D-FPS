"""Check staged game render triangles on both pads and publish the new, versioned package."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector

PROJECT=Path(__file__).resolve().parents[4]
DATA=(PROJECT/"Content").resolve().parent
ART=DATA/"ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R19_RailFit"
OUT=ART/"PSO"
NAME="SM_AKM_RedRidge_PSO1"
REL=Path("Weapons/AKMIronSturgeon/R19")/(NAME+".uasset")


def tree(v,t):
    return BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)


def read_mesh(folder,base):
    return (np.fromfile(folder/(base+".xyz"),"<f4").reshape(-1,3),
            np.fromfile(folder/(base+".tri"),"<i4").reshape(-1,3))


v,t=read_mesh(OUT,NAME)
v=v.astype(float)
base_v,_=read_mesh(ART/"OpticChecks","pso1_4x")
above=lambda vv: {tuple(p) for p in np.round(vv[vv[:,2]>2.5].astype(float),3)}
overlap=len(above(v)&above(base_v))/len(above(base_v))
if overlap<.99: raise ValueError(f"Unexpected scope geometry change above the seat: {overlap}")
art=json.loads((ART/"R19_InspectionGeometry.json").read_text())
seat=np.array(json.loads((ART/"R19_SurfaceReady.json").read_text())["sockets_mesh_local_cm"]["RR_VisualOpticSeat"])
points=np.column_stack((-v[:,1],v[:,0],v[:,2]))+seat
scope=tree(points,t)
retreat=tree(points+[0,0,.0001],t)
groups={k:tree(np.array(c["vertices"]),np.array(c["triangles"])) for k,c in art.items()}
cross={k:len((retreat if "rail" in k else scope).overlap(groups[k])) for k in
       ["stowed_front_sight","stowed_rear_sight","upper_rail_common","upper_rail_optic_insert"]}
feet={}
for key,cx in [("rear",-1.52),("front",2.32)]:
    vertices=np.unique(points[(abs(v[:,0]-cx)<.45)&(abs(v[:,2])<.003)].round(6),axis=0)
    distances=[groups["upper_rail_common"].find_nearest(Vector(p))[3] for p in vertices]
    feet[key]={"bottom_vertices":len(distances),"contact_vertices":sum(d<.004 for d in distances),
               "max_gap_mesh_units":round(max(distances),6)}
if any(cross.values()) or not all(p["contact_vertices"]>=6 and p["max_gap_mesh_units"]<.004 for p in feet.values()):
    raise ValueError((cross,feet))
staged=DATA/"ArtProduction/AKMIronSturgeon/R19_RailFit/PSOHost/Content"/REL
official=DATA/"Content"/REL
official.parent.mkdir(parents=True,exist_ok=True)
def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
if not official.exists():
    os.link(staged,official)
elif checksum(official)!=checksum(staged): raise ValueError(f"Existing package differs: {official}")
receipt=json.loads((OUT/"imported.json").read_text())
receipt.update(package_file=str(official),sha256=checksum(official),source_blend_sha256=checksum(OUT/"PSO1_RedRidge.blend"),
               optic_mount_offset=[0,0,0],upper_original_positions_retained=overlap,triangle_intersections=cross,contacts=feet)
(OUT/"published.json").write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt))
