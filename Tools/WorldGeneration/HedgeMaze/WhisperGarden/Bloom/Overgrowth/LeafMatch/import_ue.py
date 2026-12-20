"""Import only the twelve new plant meshes. No texture, sound or R3 material writes."""
from pathlib import Path
import os, json,unreal as u
root=Path(os.environ['WG_SOURCE'])
stage=Path(os.environ['WG_STAGE'])
dest='/Game/Dungeons/HedgeMaze/WhisperGardenR5'
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():
    raise RuntimeError('Use the isolated asset host')
lib=u.EditorAssetLibrary
lib.make_directory(dest)
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
tools=u.AssetToolsHelpers.get_asset_tools()
plant=lib.load_asset('/Game/Dungeons/HedgeMaze/WhisperGardenR3/M_WG3_Flora')
if not plant: raise RuntimeError('Stage the R3 flower material and maps')
wall=lib.load_asset('/Game/Dungeons/HedgeMaze/PlanA53/Materials/M_HM_A53_Spray')
if not wall:raise RuntimeError('Stage the wall spray material and atlas')
recipe={}
for i in range(12):
    file=root/('SM_WG5_Wild%02d.fbx'%i)
    t=u.AssetImportTask()
    t.filename=str(file);t.destination_path=dest;t.automated=True;t.replace_existing=True;t.save=False
    o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.import_as_skeletal=False;o.import_materials=False;o.import_textures=False
    o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    d=o.static_mesh_import_data;d.combine_meshes=True;d.convert_scene_unit=False;d.import_uniform_scale=1.
    d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    d.auto_generate_collision=False;d.generate_lightmap_u_vs=False
    t.options=o
    tools.import_asset_tasks([t])
    a=lib.load_asset(dest+'/'+file.stem)
    # FBX may reorder the slots; use their imported names, not ordinal position.
    by_name={wall.get_name():wall,plant.get_name():plant}
    binding={}
    for j,slot in enumerate(a.get_editor_property('static_materials')):
        name=str(slot.get_editor_property('material_slot_name'))
        a.set_material(j,by_name[name])
        binding[name]=j
    if len(binding)!=2:raise RuntimeError('Missing foliage or flower slot on '+file.stem)
    lods=u.StaticMeshReductionOptions();lods.auto_compute_lod_screen_size=False;levels=[]
    for rate,screen in [(1.,1.),(.47,.395),(.17,.198),(.066,.092)]:
        opt=u.StaticMeshReductionSettings();opt.percent_triangles=rate;opt.screen_size=screen;levels.append(opt)
    lods.reduction_settings=levels
    sm.set_lods(a,lods)
    if not lib.save_loaded_asset(a,False):raise RuntimeError(file.name)
    b=a.get_bounding_box()
    recipe['wg4_wild%02d'%i]={'slots':binding,'mesh':dest+'/'+file.stem,'width':b.max.y-b.min.y,'above':b.max.z,'below':-b.min.z,'reach':-b.min.x}
(stage/'saved.json').write_text(json.dumps(recipe,indent=2))
