"""Adapt the repaired game PSO mesh to the two flat graphite scales on the Red Ridge."""
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector

PROJECT=Path(__file__).resolve().parents[4]
OUT=(PROJECT/"Content").resolve().parent/"ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R19_RailFit/PSO"
OUT.mkdir(exist_ok=True)
BLEND=PROJECT/"SourceAssets/PSO1Russian20260923/PSO1_PKM_Editable.blend"
bpy.ops.wm.open_mainfile(filepath=str(BLEND))
keep={"PSO_ScopeBody","PSO_ScopeLens","PKM_TubeRing","PKM_TopPost","PKM_ClampPlate"}
for obj in list(bpy.context.scene.objects):
    if obj.name not in keep:
        bpy.data.objects.remove(obj,do_unlink=True)

body=bpy.data.objects["PSO_ScopeBody"]
bm=bmesh.new()
bm.from_mesh(body.data)
mw=body.matrix_world.copy()
cut=bmesh.ops.bisect_plane(bm,geom=[*bm.verts,*bm.edges,*bm.faces],dist=1e-7,
    plane_co=mw.inverted()@Vector((0,0,.024)),
    plane_no=(mw.to_3x3().transposed()@Vector((0,0,1))).normalized(),clear_inner=True)
edges=[e for e in cut["geom_cut"] if isinstance(e,bmesh.types.BMEdge) and e.is_boundary]
caps=bmesh.ops.holes_fill(bm,edges=edges,sides=0)["faces"]
for face in caps:
    face.material_index=0
    face.smooth=False
bm.to_mesh(body.data)
bm.free()
body.data.update()
mat=bpy.data.objects["PKM_ClampPlate"].data.materials[0]


def pad(name,center):
    # Flat bottoms follow two separate scale crowns in the authored game mesh.
    verts=[]
    for height,along,across,chamfer in [(0,.0033,.0064,.0011),(.002,.0038,.0072,.0014),
                                        (.0069,.0057,.011,.002),(.0114,.0064,.013,.0024)]:
        for x,y in [(-along+chamfer,-across),(along-chamfer,-across),(along,-across+chamfer),
                    (along,across-chamfer),(along-chamfer,across),(-along+chamfer,across),
                    (-along,across-chamfer),(-along,-across+chamfer)]:
            verts.append((center+x,y,height))
    faces=[tuple(reversed(range(8)))]
    for ring in range(3):
        for i in range(8):
            j=(i+1)%8
            faces.append((8*ring+i,8*ring+j,8*ring+j+8,8*ring+i+8))
    faces.append(tuple(range(24,32)))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    mesh.materials.append(mat)
    uv=mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        axes=sorted(range(3),key=lambda k:abs(poly.normal[k]))[:2]
        for i in poly.loop_indices:
            p=mesh.vertices[mesh.loops[i].vertex_index].co
            uv.data[i].uv=(.39+p[axes[0]]*11.,.41+p[axes[1]]*11.)
    bevel=ob.modifiers.new("Graphite edge highlight","BEVEL")
    bevel.width=.00018
    bevel.segments=2
    bevel.limit_method="ANGLE"
    bevel.affect="EDGES"
    bpy.context.view_layer.objects.active=ob
    bpy.ops.object.modifier_apply(modifier=bevel.name)


pad("Red Ridge rear graphite pad",-.0152)
pad("Red Ridge forward graphite pad",.0232)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"PSO1_RedRidge.blend"))
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.fbx(filepath=str(OUT/"SM_AKM_RedRidge_PSO1.fbx"),use_selection=True,
    object_types={"MESH"},axis_forward="-Y",axis_up="Z",bake_anim=False,mesh_smooth_type="FACE",use_tspace=True)
