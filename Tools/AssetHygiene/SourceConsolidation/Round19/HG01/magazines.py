from hg_inputs import workspace
import bpy,json
root,out,master = workspace('magazines')
bpy.ops.wm.open_mainfile(filepath=str(master),load_ui=False,use_scripts=False)
counts={}
for name in ['SM_M1911_Polymer_Standard','SM_M1911_Polymer_Long']:
    mag=bpy.data.objects[name]
    bpy.ops.object.select_all(action="DESELECT")
    mag.select_set(True)
    bpy.context.view_layer.objects.active=mag
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')), use_selection=True, object_types={"MESH"},
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
            use_tspace=True, bake_anim=False, path_mode="STRIP")
    mesh=mag.data
    mesh.calc_loop_triangles()
    rounds=[p for p in mesh.polygons if 'Counter' in mesh.materials[p.material_index].name]
    counts[name]=dict(total_tris=len(mesh.loop_triangles),counter_tris=sum(len(p.vertices)-2 for p in rounds),uv1_buckets=sorted({round(mesh.uv_layers[1].data[i].uv.x,4) for p in rounds for i in p.loop_indices}))
(out/'counts.json').write_text(json.dumps(counts,indent=2),encoding='utf8')
