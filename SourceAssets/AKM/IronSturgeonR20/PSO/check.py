"""Measure visible gaps and paint contact at the seat using editor render LOD triangles."""
import json
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PROJECT=Path(__file__).resolve().parents[4]
ART=(PROJECT/"Content").resolve().parent/"ArtProduction/SourceAssets/Weapons/AKMIronSturgeon"
R19=ART/"R19_RailFit"
OUT=ART/"R20_ReceiverFit/PSO"
NAME="SM_AKM_RedRidge_PSO1"
seat=np.asarray(json.loads((R19/"R19_SurfaceReady.json").read_text())["sockets_mesh_local_cm"]["RR_VisualOpticSeat"])
groups=json.loads((R19/"R19_InspectionGeometry.json").read_text())


def bvh(vertices,triangles):
    return BVHTree.FromPolygons(vertices.tolist(),triangles.tolist(),all_triangles=True)


def optic_mesh(path):
    vertices=np.fromfile(path/(NAME+".xyz"),"<f4").reshape(-1,3).astype(float)
    faces=np.fromfile(path/(NAME+".tri"),"<i4").reshape(-1,3)
    return vertices,faces


def group_bvh(key):
    data=groups[key]
    points=np.array(data["vertices"])-seat
    local=np.c_[points[:,1],-points[:,0],points[:,2]]
    return bvh(local,np.asarray(data["triangles"]))


def evaluate(folder,rail,irons):
    v,t=optic_mesh(folder)
    mesh=bvh(v,t)
    lifted=bvh(v+np.array([0.,0.,.0001]),t)
    collisions={name:len(node.overlap(lifted if "rail" in name else mesh)) for name,node in irons.items()}
    coverage={}
    for label,direction in [("side",(0,1,0)),("oblique",(.38,1,.075))]:
        axis=Vector(direction).normalized()
        hit=total=0
        for x in np.linspace(-2.4,2.75,110):
            for z in np.linspace(.09,.91,24):
                target=Vector((x,0.,z))
                total+=1
                hit+=mesh.ray_cast(target+axis*18.,-axis,36.)[0] is not None
        coverage[label]={"sampled_rays":total,"covered_rays":hit,"coverage":round(hit/total,4)}
    islands=groups["upper_rail_common"]["islands"]
    contacts={}
    dx,dy=.035,.035
    UP=Vector((0,0,1))
    for x in np.arange(-3.47,3.49,dx):
        for y in np.arange(-1.24,1.24,dy):
            loc,_,face,_=rail.ray_cast(Vector((x,y,.02)),-UP,1.)
            if loc is None or abs(loc.z)>.001:
                continue
            point,_,_,gap=mesh.ray_cast(loc-.002*UP,UP,5.)
            if point is not None and abs(gap-.002)<.002:
                island=next(i["object"] for i in islands if i["first_triangle"]<=face<i["first_triangle"]+i["triangles"])
                contacts[island]=contacts.get(island,0)+1
    return dict(sight_and_rail_crossings=collisions,visible_fairing_coverage=coverage,
                contacting_scales=contacts,contact_area_art_units_squared=round(sum(contacts.values())*dx*dy,4))


def inspect():
    rail=group_bvh("upper_rail_common")
    trees={k:group_bvh(k) for k in ("upper_rail_common","upper_rail_optic_insert","stowed_front_sight","stowed_rear_sight")}
    before=evaluate(R19/"PSO",rail,trees)
    after=evaluate(OUT,rail,trees)
    old,_=optic_mesh(R19/"PSO")
    new,_=optic_mesh(OUT)
    def upper(v):return {tuple(p) for p in v[v[:,2]>3.22].round(4)}
    if upper(old)!=upper(new):raise RuntimeError("Upper tube, lens or existing band moved")
    imported=json.loads((OUT/"imported.json").read_text())
    prior=json.loads((R19/"PSO/published.json").read_text())
    if any(prior[k]!=imported[k] for k in ("materials","sockets")):raise RuntimeError("Optic material or socket changed")
    report=dict(previous=before,revision=after,method="Render LOD0; fixed orthographic rays through the formerly open visual band; crest contact sampled on a uniform XY grid.",upper_tube_positions_unchanged=True)
    print(json.dumps(report),flush=True)
    if any(after["sight_and_rail_crossings"].values()):raise RuntimeError("Intersections in staged art")
    if min(v["coverage"] for v in after["visible_fairing_coverage"].values())<.98:raise RuntimeError("Open seam beneath centre")
    if after["contact_area_art_units_squared"]<before["contact_area_art_units_squared"]*2:raise RuntimeError("Insufficient broad crest contact")
    (OUT/"fit.json").write_text(json.dumps(report,indent=2),encoding="utf8")


if __name__=="__main__":inspect()
