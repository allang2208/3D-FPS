"""Sculpt the Red Ridge optic's continuous graphite side fairing in the art master."""
from pathlib import Path
import math
import bpy
import bmesh

PROJECT = Path(__file__).resolve().parents[4]
WEAPON = (PROJECT/"Content").resolve().parent/"ArtProduction/SourceAssets/Weapons/AKMIronSturgeon"
PREVIOUS = WEAPON/"R19_RailFit/PSO/PSO1_RedRidge.blend"
OUT = WEAPON/"R20_ReceiverFit/PSO"
STEM = "SM_AKM_RedRidge_PSO1"


def sculpt():
    bpy.ops.wm.open_mainfile(filepath=str(PREVIOUS))
    mat = bpy.data.objects["PKM_ClampPlate"].data.materials[0]
    for name in ("PKM_ClampPlate","PKM_TopPost","Red Ridge rear graphite pad","Red Ridge forward graphite pad"):
        bpy.data.objects.remove(bpy.data.objects[name],do_unlink=True)
    # Source dimensions below are in the project's imported mesh space. The
    # crest stays level. Both decorative outer cheeks overlap the rail's
    # silhouette and the opaque centre shades the three embossed scales.
    stations = [
        (-3.48,.29,-.025),(-3.35,.49,-.20),(-3.04,.81,-.49),(-2.73,1.10,-.586),
        (-2.38,1.83,-.586),(-2.11,2.67,-.586),(-1.87,3.07,-.586),
        (-1.60,3.16,-.586),(1.54,3.16,-.586),(1.83,3.11,-.586),
        (2.10,2.76,-.586),(2.36,2.02,-.586),(2.58,1.34,-.586),
        (2.83,.97,-.586),(3.08,.76,-.51),(3.34,.48,-.25),(3.49,.29,-.025)]
    verts,faces=[],[]
    for along,height,hem in stations:
        # The inner face covers the rail engraving from the side. A small
        # recessed fold catches the same satin highlight as the receiver.
        side=[(.97,0.),(1.245,0.),(1.313,-.02),(1.365,hem),
              (1.52,hem),(1.646,hem+.115),(1.674,.08),
              (1.694,.152),(1.685,.197),(1.607,.210),(1.615,.237),
              (1.713,.265),(1.751,.281),
              (1.69,.283+(height-.283)*.19),(1.57,.283+(height-.283)*.43),
              (1.37,.283+(height-.283)*.67),(1.16,.283+(height-.283)*.90),
              (1.00,height)]
        ring=side+[(-across,z) for across,z in reversed(side)]
        verts.extend((along*.01,across*.01,z*.01) for across,z in ring)
    count=len(ring)
    for a in range(len(stations)-1):
        for k in range(count):
            h=(k+1)%count
            faces.append([a*count+k,a*count+h,(a+1)*count+h,(a+1)*count+k])
    faces+=[list(reversed(range(count))),list(range(len(verts)-count,len(verts)))]
    mesh=bpy.data.meshes.new("Red Ridge graphite seat fairing")
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(mat)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    seat=bpy.data.objects.new("Red Ridge | swept continuous seat",mesh)
    bpy.context.scene.collection.objects.link(seat)
    uv=mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        axes=sorted(range(3),key=lambda k:abs(poly.normal[k]))[:2]
        for loop in poly.loop_indices:
            point=mesh.vertices[mesh.loops[loop].vertex_index].co
            uv.data[loop].uv=(.39+point[axes[0]]*11,.41+point[axes[1]]*11)
    bpy.context.view_layer.objects.active=seat
    bevel=seat.modifiers.new("Graphite lip edge", "BEVEL")
    bevel.width=.00016
    bevel.segments=2
    bevel.limit_method="ANGLE"
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    mesh=seat.data
    for face in mesh.polygons:
        face.use_smooth=True
    mesh.set_sharp_from_angle(angle=math.radians(32))
    OUT.mkdir(parents=True,exist_ok=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"PSO1_RedRidge_R20.blend"))
    tri=seat.modifiers.new("Render triangles","TRIANGULATE")
    tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.fbx(filepath=str(OUT/(STEM+".fbx")),use_selection=True,
        object_types={"MESH"},axis_forward="-Y",axis_up="Z",bake_anim=False,
        mesh_smooth_type="FACE",use_tspace=True)


if __name__=="__main__":
    sculpt()
