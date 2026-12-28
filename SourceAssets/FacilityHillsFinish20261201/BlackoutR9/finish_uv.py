"""Bake split Mikk frames from metric trim islands. Leave the editable quad versions intact."""
import sys,math,bpy,runpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from batch import *
def cut_joint(key):
    return 'VentilationLoop_Shell' in key or 'AnatomyTheatre_RadialStairs' in key
prepare=runpy.run_path(str(ROOT/'Tools/WorldGeneration/VillageWindmill/repair_windmill_tangents.py'))['prepare']
def exchange(key,dest):
    bpy.ops.wm.open_mainfile(filepath=str(SRC/'Components'/(key+'.blend')),load_ui=False)
    o=next(x for x in bpy.context.scene.objects if x.type=='MESH')
    bpy.context.view_layer.objects.active=o
    o.select_set(True)
    mod=o.modifiers.new('Lock trim diagonals','TRIANGULATE')
    mod.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    mesh=o.data
    if cut_joint(key):
        # Legacy radial stair nosings and vent mitres have coincident cap ears.
        # Weld only sub-millimetre slivers, then split the remaining face normals.
        import bmesh
        if mesh.has_custom_normals:bpy.ops.mesh.customdata_custom_splitnormals_clear()
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00005)
        bmesh.ops.dissolve_degenerate(bm,dist=.00003,edges=list(bm.edges))
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        bad=[f for f in bm.faces if not math.isfinite(f.calc_area()) or f.calc_area()<1.e-9]
        if bad:bmesh.ops.delete(bm,geom=bad,context='FACES')
        bm.normal_update()
        for f in bm.faces:f.smooth=False
        bm.to_mesh(mesh);bm.free();mesh.update()
    uv=mesh.uv_layers[0].data
    for poly in mesh.polygons:
        indices=list(poly.loop_indices)
        a,b,c=[uv[j].uv for j in indices]
        area=abs((b.x-a.x)*(c.y-a.y)-(c.x-a.x)*(b.y-a.y))
        if not cut_joint(key) and area>max(1.e-10,poly.area*.0001):continue
        # A sliver interpolated exactly on a former UV seam has no derivative.
        # Reproject the sliver only, preserving the source UVs on adjacent faces.
        n=poly.normal;u=n.orthogonal().normalized();v=n.cross(u)
        for j in indices:
            p=mesh.vertices[mesh.loops[j].vertex_index].co
            uv[j].uv=(p.dot(u)*.8,p.dot(v)*.8)
        if cut_joint(key):
            for layer in list(mesh.uv_layers)[1:]:
                for j in indices:layer.data[j].uv=uv[j].uv
    mesh.update()
    temp=SRC/'TangentSource'/(key+'.fbx')
    temp.parent.mkdir(exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=str(temp),use_selection=True,axis_forward='Y',axis_up='Z',
        use_mesh_modifiers=False,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        mesh_smooth_type='FACE',use_tspace=True,bake_anim=False,add_leaf_bones=False)
    prepare(temp,dest)
for key,record in read(BATCH/'components.json').items():
    dest=SRC/'TangentExchange'/(key+'.fbx')
    if isinstance(record,dict) and (not dest.exists() or cut_joint(key)):exchange(key,dest)
