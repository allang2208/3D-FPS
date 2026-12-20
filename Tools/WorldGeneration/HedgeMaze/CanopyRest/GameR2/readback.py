from pathlib import Path
import os,json,unreal as u
stage=Path(os.environ['T8_HOST'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('private host required')
L=u.EditorAssetLibrary
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.get_default_object(u.StaticMeshEditorSubsystem)
dest='/Game/Dungeons/HedgeMaze/CanopyRestR2/'
receipt={}
for name in ['SM_CR2_Oak','SM_CR2_Rest','SM_CR2_Coping']:
    a=L.load_asset(dest+name)
    rec={'levels':[a.get_num_triangles(i) for i in range(sub.get_lod_count(a))],
         'sizes':list(sub.get_lod_screen_sizes(a)),'convex':sub.get_convex_collision_count(a),
         'nanite':a.get_editor_property('nanite_settings').enabled,
         'materials':[a.get_material(i).get_name() for i in range(len(a.get_editor_property('static_materials')))],
         'uvs':[sub.get_num_uv_channels(a,i) for i in range(sub.get_lod_count(a))],
         'nanite_data':{str(k):str(L.get_tag_values(dest+name).get(k)) for k in L.get_tag_values(dest+name) if 'NaniteTriangles' in str(k)}}
    receipt[name]=rec
    print('T8 mesh',name,rec,flush=True)
(stage/'readback.json').write_text(json.dumps(receipt,indent=1))
