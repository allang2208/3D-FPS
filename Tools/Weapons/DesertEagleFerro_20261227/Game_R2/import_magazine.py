# Ferro MK.IV, background UE asset authoring. No changes to the factory skeleton or shared attachments.
import os
import json
from pathlib import Path
import unreal as u

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Must run inside UnrealEditor-Cmd -run=pythonscript")


PROD_DIR=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R2'
TEX_SRC=PROD_DIR/'Textures'
FBX_SRC=PROD_DIR/'FBX'
ICON_SRC=PROD_DIR/'IconsOut'
PKG_ROOT='/Game/Weapons/DesertEagle/FerroMKIV_20261228'
PKG_TEX  = f"{PKG_ROOT}/Textures"
PKG_MAT  = f"{PKG_ROOT}/Materials"

E       = u.EditorAssetLibrary
AT      = u.AssetToolsHelpers.get_asset_tools()
SM_SUB=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def magazine(mi_body):
    asset_name='SM_Ferro_ExtMag'
    dest_dir=PKG_ROOT
    ue_path=dest_dir+'/'+asset_name
    import shutil
    before=PROD_DIR/'Before'/'SM_Ferro_ExtMag.uasset'
    if not before.exists():shutil.copy2(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/(ue_path[6:]+'.uasset'),before)
    fbx_path=FBX_SRC/(asset_name+'.fbx')
    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_as_skeletal", False)
    opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    sm_data = opts.static_mesh_import_data
    sm_data.set_editor_property("combine_meshes", True)
    sm_data.set_editor_property("auto_generate_collision", False)
    sm_data.set_editor_property("generate_lightmap_u_vs", False)
    sm_data.set_editor_property("remove_degenerates", True)
    sm_data.set_editor_property("build_nanite", False)
    sm_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sm = u.load_asset(ue_path)
    assert sm is not None, f"Failed importing FBX -> {ue_path}"


    mats=list(sm.static_materials)
    tube=u.load_asset('/Game/Weapons/DesertEagle/R12/Materials/M_DE50_Mag')
    for m in mats:
        m.set_editor_property('material_interface',mi_body if 'Shell' in str(m.material_slot_name) else tube)
    sm.set_editor_property('static_materials',mats)
    # Non-Nanite, NoCollision, allow_cpu_access=False
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)
    SM_SUB.remove_collisions(sm)

    # Set clean 3 explicit LODs matching existing HX10/RD01/NT4S/RL01/ext_mag attachments
    lods = [
        u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
        u.StaticMeshReductionSettings(percent_triangles=0.45, screen_size=0.25),
        u.StaticMeshReductionSettings(percent_triangles=0.22, screen_size=0.08),
    ]
    SM_SUB.set_lods_with_notification(
        sm, u.StaticMeshReductionOptions(reduction_settings=lods, auto_compute_lod_screen_size=False), apply_changes=True
    )
    for li in range(SM_SUB.get_lod_count(sm)):
        cfg = SM_SUB.get_lod_build_settings(sm, li)
        cfg.set_editor_property("remove_degenerates", True)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", False)
        SM_SUB.set_lod_build_settings(sm, li, cfg)


    assert E.save_loaded_asset(sm,False)
    (PROD_DIR/'magazine_import.json').write_text(json.dumps(dict(mesh=sm.get_path_name(),lods=SM_SUB.get_lod_count(sm),materials=[i.material_interface.get_path_name() for i in mats]),indent=2),encoding='utf-8')
if __name__=='__main__':
    magazine(u.load_asset(PKG_MAT+'/MI_DE50_Ferro_Shell'))
