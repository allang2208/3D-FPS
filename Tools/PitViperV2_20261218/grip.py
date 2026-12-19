"""Preserve the four grip materials and UV rail; simplify the two replaceable skins, not the gun skin."""
from pathlib import Path
import bpy,bmesh,json
tool=Path(__file__).resolve().parent;project=tool.parents[1]
src=project/'SourceAssets'
job=project/'Work'/tool.name
out=job/'Export/Grips';out.mkdir(exist_ok=True,parents=True)
rows={}
for folder,label,budget in [('PitViper2011CommonLongitudinalGrips20261003','GripSurface',12400),('PitViper2011ViperLongitudinalGrip20261003','VipViperGrip',16500)]:
    name='SM_PitViper2011_'+label
    bpy.ops.wm.open_mainfile(filepath=str(src/folder/'Exports'/(name+'_Editable.blend')),load_ui=False)
    bpy.context.preferences.filepaths.save_version=0
    ob=bpy.data.objects[name]
    bpy.ops.object.select_all(action='DESELECT');ob.hide_set(False);ob.select_set(True);bpy.context.view_layer.objects.active=ob
    count=lambda:sum(len(f.vertices)-2 for f in ob.data.polygons)
    start=count()
    # Lock open borders and the inlay boundary. QEM collapse keeps the fitted contact curvature.
    bm=bmesh.new();bm.from_mesh(ob.data)
    bm.verts.index_update()
    locked=set()
    for e in bm.edges:
        if e.is_boundary or (e.is_manifold and e.link_faces[0].material_index!=e.link_faces[1].material_index):
            locked.update(v.index for v in e.verts)
    bm.free()
    vg=ob.vertex_groups.new(name='Skin interior')
    vg.add([i for i in range(len(ob.data.vertices)) if i not in locked],1.0,'REPLACE')
    mod=ob.modifiers.new('Skin redistribution','DECIMATE');mod.decimate_type='COLLAPSE'
    mod.ratio=budget/start;mod.use_collapse_triangulate=True;mod.vertex_group=vg.name;mod.vertex_group_factor=18.
    bpy.ops.object.modifier_apply(modifier=mod.name)
    group=ob.vertex_groups.get('Skin interior')
    if group is not None:ob.vertex_groups.remove(group)
    rows[name]=dict(base=start,triangles=count(),layers=[l.name for l in ob.data.uv_layers],slots=[m.name for m in ob.data.materials])
    outname=out/(name+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(outname),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=False,path_mode='STRIP')
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')),compress=True)
    print('OVERLAY',label,rows[name],flush=True)
(out/'overlays.json').write_text(json.dumps(rows,indent=2))
