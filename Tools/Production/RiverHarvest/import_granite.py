"""Import only plain harvestable granite into the isolated publishing project."""
import unreal as u
from pathlib import Path
import json,os
root=Path(os.environ['HARVEST_AUTHOR_ROOT']).resolve()
report=Path(os.environ['HARVEST_RECEIPT']).resolve()
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if project!=report.parent/'Host' or '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError('Only the isolated host may write these packages.')
out='/Game/WorldGeneration/TemperateHills/OreRocks'
A=u.AssetToolsHelpers.get_asset_tools()
E=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def save(asset):
    if not E.save_loaded_asset(asset,False):raise RuntimeError('Save failed '+asset.get_name())
    return asset.get_path_name()
def get(name,cls,factory):
    return u.load_asset(out+'/'+name) if E.does_asset_exist(out+'/'+name) else A.create_asset(name,out,cls,factory)
def load_source(f,dest,fbx=False):
    t=u.AssetImportTask()
    t.filename=str(f)
    t.destination_path=dest
    t.destination_name=f.stem
    t.automated=True
    t.replace_existing=True
    t.replace_existing_settings=True
    t.save=False
    if fbx:
        opts=u.FbxImportUI()
        opts.automated_import_should_detect_type=False
        opts.import_mesh=True
        opts.import_as_skeletal=False
        opts.import_animations=False
        opts.import_materials=False
        opts.import_textures=False
        opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        data=opts.static_mesh_import_data
        data.combine_meshes=True
        data.auto_generate_collision=False
        data.one_convex_hull_per_ucx=True
        data.convert_scene_unit=True
        data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        data.set_editor_property("generate_lightmap_u_vs",False)
        t.factory=u.FbxFactory()
        t.options=opts
    A.import_asset_tasks([t])
    asset=u.load_asset(dest+'/'+f.stem)
    if not asset:raise RuntimeError('Import failed '+str(f))
    asset.modify()
    return asset

# Preserve the current render materials. The four UCX sets have already been scaled in Blender.
entries=json.loads((root/'variants.json').read_text(encoding='utf8'))
if len(entries)!=4:raise RuntimeError('Four variants required')
cob=u.load_asset('/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_b/vgincgwmw_tier_2/StaticMeshes/vgincgwmw_tier_2')
if not cob or not cob.get_material(0):raise RuntimeError('Missing river stone source')
collision=getattr(u,"ScriptCollisionShapeType",None) or u.ScriptingCollisionShapeType
sm.remove_collisions_with_notification(cob,False)
sm.add_simple_collisions_with_notification(cob,collision.NDOP26,False)
setup=cob.get_editor_property("body_setup")
if not setup or not len(setup.get_editor_property("agg_geom").get_editor_property("convex_elems")):raise RuntimeError("No rock hull")
setup.set_editor_property("collision_trace_flag",u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
save(cob)
records=[]
for entry in entries:
    name=entry['name']
    if name not in [f'SM_LS_Rock_0{i}A_Stone' for i in range(4)]:raise ValueError(name)
    key=entry.get('variant','')
    mi=u.load_asset(out+'/MI_OreHost_Stone'+('_'+key if key else ''))
    if not mi:raise RuntimeError('Missing material for '+name)
    asset=load_source(root/'FBX'/(name+'.fbx'),out,True)
    if len(asset.get_editor_property("static_materials"))!=1:raise RuntimeError("Expected 1 slot "+name)
    asset.set_material(0,mi)
    ns=asset.get_editor_property("nanite_settings")
    ns.enabled=True
    ns.explicit_tangents=True
    ns.keep_percent_triangles=1.0
    ns.generate_fallback=u.NaniteGenerateFallback.ENABLED
    ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles=1.0
    asset.set_editor_property("nanite_settings",ns)
    settings=u.StaticMeshReductionOptions()
    levels=[]
    for ratio,screen in [(1.,1.),(.25,.42),(.067,.20),(.018,.07)]:
        level=u.StaticMeshReductionSettings()
        level.percent_triangles=ratio
        level.screen_size=screen
        levels.append(level)
    settings.reduction_settings=levels
    settings.auto_compute_lod_screen_size=False
    sm.set_lods(asset,settings)
    body=asset.get_editor_property('body_setup')
    convex=len(body.get_editor_property("agg_geom").get_editor_property("convex_elems"))
    lods=sm.get_lod_count(asset)
    box=asset.get_bounding_box()
    if not asset.get_editor_property("nanite_settings").enabled:
        raise RuntimeError("Nanite was lost during import: "+name)
    if convex<1 or convex!=entry['hulls'] or lods!=4 or abs(box.min.z+45.)>1.:
        raise RuntimeError(f"{name} import contract failed: UCX={convex} LOD={lods} root={box.min.z}")
    save(asset)
    rec=dict(path=asset.get_path_name(),material=mi.get_path_name(),slots=1,lods=lods,convex_col=convex,
        verts_lod0=sm.get_number_verts(asset,0),source_tris=entry['tris'],size_cm=list((box.max-box.min).to_tuple()),
        min_z_cm=box.min.z,max_z_cm=box.max.z)
    u.log("GRANITE saved "+str(rec))
    records.append(rec)
report.write_text(json.dumps(dict(meshes=records,cobble=cob.get_path_name()),indent=2),encoding='utf8')
