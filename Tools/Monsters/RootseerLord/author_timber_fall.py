"""Build single-island timber rigid bodies and compound UCX from the seven V10 cuts."""
import json
import os
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector
import numpy as np

ART = Path(os.environ.get("FPSGAME_ART_PRODUCTION", "F:/FPSGAMEData/ArtProduction"))
BASE = Path(os.environ.get("FPSGAME_MONSTER_SOURCE", ART / "SourceAssets/Monsters")) / "RootseerLord"
SOURCE = BASE / "Exports/DeathDebris"
OUT = BASE / "TimberFall_20261230"
PREFIX = "SM_RootseerLord_Debris_"
GAME = "/Game/Monsters/RootseerLord/DeathDebris/TimberFall/"
ORIGINAL = json.loads((ART / "RootseerLord/V1_RigAndBaseMotion/death_debris_receipt.json").read_text(encoding="utf-8"))
META = {piece["name"].removeprefix(PREFIX):piece for piece in ORIGINAL["debris"]}
MOTHER = Path(__file__).resolve().parents[3] / "Source/FPSGAME/Monsters"

# Largest continuous cut of each crown and six smaller offcuts from the same donor branches.
CROWNS = ["AntlerOuterL","AntlerUpperL","AntlerCenter","AntlerUpperR","AntlerOuterR"]
SPECS = [(name, name, 0, 4) for name in CROWNS]
SPECS += [("BarkA","BarkFungiSlab",0,4), ("BarkB","BarkFungiSlab",1,3)]
SPECS += [(f"Root{i}", "MyceliumRootClump", rank, 3) for i,rank in enumerate((0,1,2,4))]
SPECS += [(f"Twig{i}", name, rank, 2) for i,(name,rank) in enumerate([
    ("AntlerOuterL",1),("AntlerUpperL",1),("AntlerCenter",1),("AntlerUpperR",1),
    ("AntlerOuterR",1),("AntlerUpperL",2)])]


def read_cut(donor):
    bpy.ops.import_scene.fbx(filepath=str(SOURCE / (PREFIX+donor+"_LOD0.fbx")), use_anim=False)
    obj=next(o for o in bpy.context.selected_objects if o.type=="MESH")
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bpy.data.objects.remove(obj,do_unlink=True)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.005)
    bm.verts.index_update()
    groups=[]
    for v in bm.verts:
        if v.tag: continue
        queue=[v]
        v.tag=True
        for cur in queue:
            for e in cur.link_edges:
                w=e.other_vert(cur)
                if not w.tag:
                    queue.append(w)
                    w.tag=True
        area=sum(f.calc_area() for f in {f for w in queue for f in w.link_faces})
        groups.append((area,{w.index for w in queue}))
    groups.sort(key=lambda g:-g[0])
    return bm,groups


def object_from_bm(bm,name):
    mesh=bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def centroid(bm):
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    volume=0.
    centre=Vector()
    for f in bm.faces:
        a,b,c=(v.co for v in f.verts)
        dv=a.dot(b.cross(c))/6
        volume+=dv
        centre+=(a+b+c)*(dv*.25)
    if abs(volume)>.01 and all(e.is_manifold for e in bm.edges):
        return centre/volume,abs(volume)
    # A thin open chip can have an ill-defined signed volume.
    area=sum(f.calc_area() for f in bm.faces)
    return sum((f.calc_center_median()*f.calc_area() for f in bm.faces),Vector())/area, area*.68


def compound(bm,name,count):
    # Split along the major axis. Points on each cut plane come from the
    # actual triangle edges. No bounding-box corners outside the wood.
    bm.verts.index_update()
    pts=np.asarray([list(v.co) for v in bm.verts])
    edges=np.asarray([[v.index for v in e.verts] for e in bm.edges])
    _,axes=np.linalg.eigh(np.cov(pts.T))
    t=pts@axes[:,-1]
    cuts=np.linspace(t.min(),t.max(),count+1)
    hulls=[]
    for idx,(lo,hi) in enumerate(zip(cuts,cuts[1:])):
        cloud=[pts[(t>=lo)&(t<=hi)]]
        for plane in (lo,hi):
            mask=(t[edges[:,0]]-plane)*(t[edges[:,1]]-plane)<0
            if mask.any():
                a,b=edges[mask].T
                u=((plane-t[a])/(t[b]-t[a]))[:,None]
                cloud.append(pts[a]+u*(pts[b]-pts[a]))
        h=bmesh.new()
        for point in np.vstack(cloud): h.verts.new(point)
        bmesh.ops.remove_doubles(h,verts=list(h.verts),dist=.025)
        bmesh.ops.convex_hull(h,input=list(h.verts),use_existing_faces=False)
        bmesh.ops.delete(h,geom=[v for v in h.verts if not v.link_faces],context="VERTS")
        bmesh.ops.recalc_face_normals(h,faces=list(h.faces))
        hull=object_from_bm(h,f"UCX_{name}_{idx:02d}")
        hull.display_type="WIRE"
        hull.hide_render=True
        hulls.append(hull)
        h.free()
    return hulls


def export(objects,output):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects: o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.export_scene.fbx(filepath=str(output), use_selection=True, object_types={"MESH"},
        global_scale=1.,apply_unit_scale=True,apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",axis_up="Z",mesh_smooth_type="FACE",bake_anim=False)


def piece(tag,donor,rank,count):
    raw,groups=donors[donor]
    cut=raw.copy()
    cut.verts.index_update()
    keep=groups[rank][1]
    bmesh.ops.delete(cut,geom=[v for v in cut.verts if v.index not in keep], context="VERTS")
    for f in cut.faces: f.material_index=0
    offset,volume=centroid(cut)
    cut.transform(Matrix.Translation(-offset))
    name="SM_Rootseer_Fall_"+tag
    visual=object_from_bm(cut,name)
    hulls=compound(cut,name,count)
    # Prioritize the silhouette at LOD1, especially endpoints that touch the floor.
    exterior=bmesh.new()
    for v in cut.verts: exterior.verts.new(v.co)
    bmesh.ops.convex_hull(exterior,input=list(exterior.verts),use_existing_faces=False)
    extreme={tuple(round(x,4) for x in v.co) for v in exterior.verts if v.link_faces}
    exterior.free()
    cut.free()
    export([visual]+hulls,OUT/(name+"_LOD0.fbx"))
    low=visual.copy()
    low.data=visual.data.copy()
    bpy.context.scene.collection.objects.link(low)
    group=low.vertex_groups.new(name="Interior")
    group.add([v.index for v in low.data.vertices if tuple(round(x,4) for x in v.co) not in extreme],1.0,"REPLACE")
    dec=low.modifiers.new("Interior reduction","DECIMATE")
    dec.ratio=.53
    dec.vertex_group=group.name
    dec.vertex_group_factor=100.
    dec.use_collapse_triangulate=True
    bpy.context.view_layer.objects.active=low
    bpy.ops.object.modifier_apply(modifier=dec.name)
    export([low],OUT/(name+"_LOD1.fbx"))
    low.hide_viewport=low.hide_render=True
    for h in hulls: h.hide_set(True)
    com=Vector(META[donor]["rest_com_cm"])+offset
    return dict(tag=tag,asset=name,donor=donor,island=rank,bone=META[donor]["bone_anchor"],
                rest_cm=[com.x,-com.y,com.z],kg=round(max(.04,min(volume*.00058,11.0)),4),
                hulls=count,lod_faces=[len(visual.data.polygons),len(low.data.polygons)])


OUT.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system="METRIC"
bpy.context.scene.unit_settings.scale_length=.01
donors={key:read_cut(key) for key in META}
records=[piece(*spec) for spec in SPECS]
for bm,_ in donors.values(): bm.free()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"TimberFall_CM.blend"))
(OUT/"pieces.json").write_text(json.dumps(records,indent=2),encoding="utf-8")
lines=["// Generated by Tools/Monsters/RootseerLord/author_timber_fall.py. Centimetres, kg."]
for item in records:
    path=GAME+item["asset"]+"."+item["asset"]
    x,y,z=item["rest_cm"]
    lines.append('    {TEXT("%s"), TEXT("%s"), FVector(%.4f, %.4f, %.4f), %.4ff},' %
                 (path,item["bone"],x,y,z,item["kg"]))
(MOTHER/"RootseerTimberPieces.inl").write_text("\n".join(lines)+"\n",encoding="utf8")
