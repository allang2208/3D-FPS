# Shadow Widow native asset authoring. Asset constructors share the project classic FBX pipeline.
import os,json,unreal as u
from pathlib import Path
SRC_ROOT=Path(os.environ['SW_DIR'])
CHAR_EXP_DIR=ANIM_EXP_DIR=SRC_ROOT/'Export'
TEX_DIR=SRC_ROOT/'Maps'
DEST_ROOT='/Game/Monsters/MineZombies/ShadowWidow'
DST_TEX   = f"{DEST_ROOT}/Textures"
DST_MAT   = f"{DEST_ROOT}/Materials"
DST_MESH  = f"{DEST_ROOT}/Meshes"
DST_ANIM  = f"{DEST_ROOT}/Animations"

# Classic FBX importer for deterministic 3-tier LODs & 60fps AnimSequences
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)

def must_load(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required UE asset missing: {path}")
    return obj


def save_strict(asset, label: str) -> None:
    if not asset or not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"save_loaded_asset FAILED: {label}")
    u.log_warning(f"[SAVED] {label} -> {asset.get_path_name()}")


def import_skeletal_mesh(mat_map: dict):
    EAL.make_directory(DST_MESH)
    lod0_fbx = CHAR_EXP_DIR / "SK_ShadowWidow.fbx"
    if not lod0_fbx.exists():
        raise FileNotFoundError(lod0_fbx)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = True
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH

    sd = opts.skeletal_mesh_import_data
    for k, v in (
        ("import_mesh_lods", False),
        ("vertex_color_import_option", u.VertexColorImportOption.REPLACE),
        ("use_t0_as_ref_pose", False),
        ("preserve_smoothing_groups", True),
        ("convert_scene", True),
        ("convert_scene_unit", False),
        ("import_uniform_scale", 1.0),
    ):
        try:
            sd.set_editor_property(k, v)
        except Exception:
            pass

    task = u.AssetImportTask()
    task.filename = str(lod0_fbx)
    task.destination_path = DST_MESH
    task.destination_name = "SK_ShadowWidow"
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sk = must_load(f"{DST_MESH}/SK_ShadowWidow")
    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if not skel or not phys:
        raise RuntimeError(f"Skeleton or PhysicsAsset missing: skel={skel} phys={phys}")


    mats = list(sk.get_editor_property("materials"))
    assigned = []
    for i, slot in enumerate(mats):
        sname = str(slot.get_editor_property("material_slot_name"))

        name=str(slot.get_editor_property('imported_material_slot_name'))
        chosen=mat_map.get(name) or mat_map.get(sname)
        if not chosen:raise RuntimeError(f'No binding {name} {sname}')
        slot.set_editor_property('material_interface',chosen)
        assigned.append((i,name,chosen.get_name()))
    sk.set_editor_property('materials',mats)
    save_strict(phys,'Physics')
    save_strict(skel,'Skeleton')
    # Keep the closeout LOD chain on future V11 reimports. A historical host
    # without the policy can still reproduce the original high-resolution source.
    policy_path=DST_MESH+'/LOD_SW_Lord'
    if EAL.does_asset_exist(policy_path):
        policy=must_load(policy_path)
        sk.set_editor_property('lod_settings',policy)
        editor=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        if not editor.regenerate_lod(sk,4,True,False) or editor.get_lod_count(sk)!=4:
            raise RuntimeError('Failed to regenerate Shadow Widow LODs')
    save_strict(sk,'Body')
    return sk,skel,assigned

def import_anim(clip_name: str, skel, sk) -> dict:
    src_fbx = ANIM_EXP_DIR / f"{clip_name}.fbx"
    if not src_fbx.exists():
        raise FileNotFoundError(src_fbx)
    EAL.make_directory(DST_ANIM)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skel
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION

    ao = opts.anim_sequence_import_data
    for k, v in (
        ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
        ("import_meshes_in_bone_hierarchy", False),
        ("use_default_sample_rate", False),
        ("custom_sample_rate", 60),
        ("import_bone_tracks", True),
        ("remove_redundant_keys", False),
        ("convert_scene", True),
        ("convert_scene_unit", False),
        ("import_uniform_scale", 1.0),
    ):
        try:
            ao.set_editor_property(k, v)
        except Exception:
            pass

    task = u.AssetImportTask()
    task.filename = str(src_fbx)
    task.destination_path = DST_ANIM
    task.destination_name = clip_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    anim = must_load(f"{DST_ANIM}/{clip_name}")
    try:
        anim.set_preview_mesh(sk)
    except Exception:
        pass
    play_len = float(anim.get_play_length())
    save_strict(anim, clip_name)
    return {"name": clip_name, "play_length_s": round(play_len, 4), "path": anim.get_path_name()}


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!= (Path(os.environ['SW_HOST'])/'Host').resolve():raise RuntimeError('Use the scoped authoring host')
    mapping={}
    for path in (DST_MAT,DST_TEX,DST_MESH,DST_ANIM):EAL.make_directory(path)
    for key,info in json.loads((SRC_ROOT/'slots.json').read_text()).items():
        mapping[key]=must_load(DST_MAT+'/M_SW_'+key)
    if os.environ.get('SW_ANIM_ONLY')=='1':
        sk=must_load(DST_MESH+'/SK_ShadowWidow')
        skel=sk.get_editor_property('skeleton')
        slots=json.loads((Path(os.environ['SW_HOST'])/'Imported.json').read_text())['slots']
    else:
        sk,skel,slots=import_skeletal_mesh(mapping)
    clips=[import_anim('A_'+k,skel,sk) for k in json.loads((SRC_ROOT/'clips.json').read_text())]
    save_strict(skel,'Animation skeleton')
    (Path(os.environ['SW_HOST'])/'Imported.json').write_text(json.dumps(dict(mesh=sk.get_path_name(),slots=slots,clips=clips),indent=2))
    u.log_warning('SHADOW_WIDOW_IMPORT_SAVED')
main()
