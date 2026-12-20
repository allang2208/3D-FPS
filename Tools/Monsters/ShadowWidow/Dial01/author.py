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


def material(name,mode):
    folder=DEST_ROOT+'/Dial'
    EAL.make_directory(folder)
    m=must_load(folder+'/'+name) if EAL.does_asset_exist(folder+'/'+name) else TOOLS.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    m.set_editor_property('blend_mode',mode)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('two_sided',True)
    node=MEL.create_material_expression(m,u.MaterialExpressionVertexColor,-550,0)
    amp=MEL.create_material_expression(m,u.MaterialExpressionMultiply,-260,-80)
    amp.set_editor_property('const_b',16.0)
    if not MEL.connect_material_expressions(node,'',amp,'A'):raise RuntimeError('Color')
    if not MEL.connect_material_property(amp,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('Radiance')
    if not MEL.connect_material_property(node,'A',u.MaterialProperty.MP_OPACITY):raise RuntimeError('Opacity')
    MEL.recompile_material(m)
    save_strict(m,name)
    return m.get_path_name()
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!= (Path(os.environ['SW_HOST'])/'Host').resolve():raise RuntimeError('Use the scoped authoring host')
mesh=must_load(DST_MESH+'/SK_ShadowWidow')
rec={'silk':material('M_SW_SundialGold',u.BlendMode.BLEND_ADDITIVE),'shadow':material('M_SW_SundialInk',u.BlendMode.BLEND_TRANSLUCENT)}
rec['motion']=import_anim('A_SW_Dial01',mesh.get_editor_property('skeleton'),mesh)
(Path(os.environ['SW_HOST'])/'Saved.json').write_text(json.dumps(rec,indent=2))
u.log_warning('SHADOW_DIAL_SAVED')
