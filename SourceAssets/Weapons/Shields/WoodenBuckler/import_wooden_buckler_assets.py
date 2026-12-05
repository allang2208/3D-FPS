"""Headless UE 5.8 importer for the Wooden Buckler (SM_WoodenBuckler + 2K PBR + 6x 120 fps 1P Shield clips).

Package root: /Game/Weapons/Shields/WoodenBuckler20261128/
  * Textures/T_WoodenBuckler_BaseColor (2048x2048 sRGB)
  * Textures/T_WoodenBuckler_ORM       (2048x2048 Linear TC_Masks: R=AO, G=Roughness, B=Metallic)
  * Textures/T_WoodenBuckler_Normal    (2048x2048 Linear DirectX TC_Normalmap, FlipGreenChannel=False)
  * Materials/M_WoodenBuckler          (PBR Standard)
  * SM_WoodenBuckler                   (14k LOD0 + 2 reduced LODs, Simple Collision, Grip & BossFront sockets)
  * Animations/A_Shield_Equip          (0.55 s, 120 fps)
  * Animations/A_Shield_Idle           (2.40 s, 120 fps, loop)
  * Animations/A_Shield_AttackYield    (0.60 s, 120 fps)
  * Animations/A_Shield_Guard          (2.00 s, 120 fps: 0.20 s raise + 1.80 s breath hold)
  * Animations/A_Shield_GuardHit       (0.32 s, 120 fps)
  * Animations/A_Shield_GuardBreak     (1.50 s, 120 fps)

Run via UnrealEditor-Cmd (while UE Editor GUI is closed):
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript ^
    -script=D:/FPS3D/FPSGAME/SourceAssets/Weapons/Shields/WoodenBuckler/import_wooden_buckler_assets.py ^
    -unattended -nosplash -NullRHI
"""
import json
import os
import sys
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler")
TEX_DIR = SRC_DIR / "Textures"
CLIPS_DIR = SRC_DIR / "Clips"
RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\WoodenBucklerAnim20261128")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/Shields/WoodenBuckler20261128"
ARMS_PATH = "/Game/Weapons/FrostCrystalSword20260915/Modules20260915/SK_FrostSword_Arms"
SKELETON_PATH = "/Game/Weapons/AzureRunesword20260913/SK_AzureRunesword_Manny_Skeleton"
REVISION = "WoodenBucklerAnim20261204-AvengerShieldV1"
CLIP_NAMES = ["Equip", "Idle", "AttackYield", "Guard", "GuardHit", "GuardBreak", "Bash", "Slam", "Charge", "PistolBrace", "PistolBraceHit", "Throw", "ThrowCatch"]
_ONLY_RAW = os.environ.get("SHIELD_ONLY_CLIPS", "").strip()
if _ONLY_RAW:
    CLIP_NAMES = [c.strip() for c in _ONLY_RAW.split(",") if c.strip()]
ANIMS_ONLY = ("--anims-only" in sys.argv) or (os.environ.get("SHIELD_ANIMS_ONLY", "0") == "1") or bool(_ONLY_RAW)
IMPORT_THROWN_MESH = (not ANIMS_ONLY) or (os.environ.get("SHIELD_IMPORT_THROWN_MESH", "0") == "1")

A = u.AssetToolsHelpers.get_asset_tools()
L = u.EditorAssetLibrary
M = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
if SM_SUB is None and hasattr(u, "StaticMeshEditorSubsystem"):
    try:
        SM_SUB = u.StaticMeshEditorSubsystem()
    except Exception:
        SM_SUB = None
u.log(f"SHIELD_SM_SUB {SM_SUB}")

receipt = dict(revision=REVISION, complete=False, textures={}, material="", mesh={}, animations={}, assets=[])


def save_asset(asset):
    if not asset or not L.save_loaded_asset(asset, False):
        raise RuntimeError(f"Cannot save asset: {asset}")
    path = asset.get_path_name()
    if path not in receipt["assets"]:
        receipt["assets"].append(path)


def import_file(filepath: Path, dest_dir: str, asset_name: str, options=None, factory=None):
    task = u.AssetImportTask()
    task.filename = str(filepath)
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if options is not None:
        task.options = options
    if factory is not None:
        task.factory = factory
    A.import_asset_tasks([task])
    asset = u.load_asset(f"{dest_dir}/{asset_name}")
    if not asset:
        raise RuntimeError(f"Import failed for {dest_dir}/{asset_name} from {filepath}")
    return asset


if not ANIMS_ONLY:
    # 1. Import 2K PBR Textures
    tex_specs = [
        ("BaseColor", TEX_DIR / "T_WoodenBuckler_BaseColor.png", True, u.TextureCompressionSettings.TC_DEFAULT, False),
        ("ORM", TEX_DIR / "T_WoodenBuckler_ORM.png", False, u.TextureCompressionSettings.TC_MASKS, False),
        ("Normal", TEX_DIR / "T_WoodenBuckler_Normal.png", False, u.TextureCompressionSettings.TC_NORMALMAP, False),
    ]
    textures = {}
    for key, fpath, is_srgb, comp, flip_g in tex_specs:
        if not fpath.exists():
            raise RuntimeError(f"Missing texture source: {fpath}")
        name = f"T_WoodenBuckler_{key}"
        tex = import_file(fpath, f"{PKG_ROOT}/Textures", name)
        tex.set_editor_property("srgb", is_srgb)
        tex.set_editor_property("compression_settings", comp)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tex.set_editor_property("max_texture_size", 2048)
        if key == "Normal":
            tex.set_editor_property("flip_green_channel", flip_g)
        save_asset(tex)
        textures[key] = tex
        receipt["textures"][key] = tex.get_path_name()
        u.log(f"SHIELD_TEX_SAVED {tex.get_path_name()}")

    # 2. Build PBR Material M_WoodenBuckler
    mat_path = f"{PKG_ROOT}/Materials/M_WoodenBuckler"
    mat = u.load_asset(mat_path) or A.create_asset("M_WoodenBuckler", f"{PKG_ROOT}/Materials", u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(mat)

    n_base = M.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, -260)
    n_base.set_editor_property("texture", textures["BaseColor"])
    n_base.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    M.connect_material_property(n_base, "RGB", u.MaterialProperty.MP_BASE_COLOR)

    n_orm = M.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 20)
    n_orm.set_editor_property("texture", textures["ORM"])
    n_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    M.connect_material_property(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    M.connect_material_property(n_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    M.connect_material_property(n_orm, "B", u.MaterialProperty.MP_METALLIC)

    n_nrm = M.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 300)
    n_nrm.set_editor_property("texture", textures["Normal"])
    n_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    M.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    M.recompile_material(mat)
    save_asset(mat)
    receipt["material"] = mat.get_path_name()
    u.log(f"SHIELD_MAT_SAVED {mat.get_path_name()}")

    # 3. Import StaticMesh SM_WoodenBuckler + 3 LODs + Collision + Grip/BossFront Sockets
    fbx_path = SRC_DIR / "SM_WoodenBuckler.fbx"
    meta_path = SRC_DIR / "buckler_mesh_meta.json"
    if not fbx_path.exists():
        raise RuntimeError(f"Missing FBX: {fbx_path}")
    meta = json.loads(meta_path.read_text("utf-8")) if meta_path.exists() else {}

    flag = "Interchange.FeatureFlags.Import.FBX"
    prior_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        def do_import_sm(scale_factor: float):
            opt = u.FbxImportUI()
            opt.automated_import_should_detect_type = False
            opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
            opt.import_as_skeletal = False
            opt.import_mesh = True
            opt.import_animations = False
            opt.import_materials = False
            opt.import_textures = False
            sm_data = opt.static_mesh_import_data
            sm_data.combine_meshes = True
            sm_data.auto_generate_collision = False
            sm_data.generate_lightmap_u_vs = True
            sm_data.convert_scene_unit = True
            sm_data.import_uniform_scale = scale_factor
            sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
            sm_data.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
            sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
            return import_file(fbx_path, PKG_ROOT, "SM_WoodenBuckler", options=opt, factory=u.FbxFactory())

        if L.does_asset_exist(f"{PKG_ROOT}/SM_WoodenBuckler"):
            L.delete_asset(f"{PKG_ROOT}/SM_WoodenBuckler")
        mesh = do_import_sm(1.0)
        bb = mesh.get_bounding_box()
        raw_span = max(bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z)
        u.log(f"SHIELD_MESH_IMPORTED_RAW min=({bb.min.x:.2f},{bb.min.y:.2f},{bb.min.z:.2f}) max=({bb.max.x:.2f},{bb.max.y:.2f},{bb.max.z:.2f}) span={raw_span:.2f}")
        if raw_span < 5.0:
            L.delete_asset(f"{PKG_ROOT}/SM_WoodenBuckler")
            u.log(f"SHIELD_MESH_SCALE_FIX raw_span={raw_span:.4f} -> reimporting with import_uniform_scale=100.0")
            mesh = do_import_sm(100.0)
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prior_flag}")

    # Bind PBR material on all slots
    slots = mesh.get_editor_property("static_materials")
    for i, slot in enumerate(slots):
        slot.material_interface = mat
        slots[i] = slot
    mesh.set_editor_property("static_materials", slots)

    # Configure 3 LODs (LOD0 100%, LOD1 55%, LOD2 25%) & simple collision
    red_opts = u.StaticMeshReductionOptions()
    lod0 = u.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0)
    lod1 = u.StaticMeshReductionSettings(percent_triangles=0.55, screen_size=0.35)
    lod2 = u.StaticMeshReductionSettings(percent_triangles=0.25, screen_size=0.12)
    red_opts.reduction_settings = [lod0, lod1, lod2]
    red_opts.auto_compute_lod_screen_size = False
    if SM_SUB is not None:
        set_lod_ret = SM_SUB.set_lods(mesh, red_opts)
        u.log(f"SHIELD_SET_LODS_RET sub={set_lod_ret}")
        col_enum = getattr(u, "ScriptCollisionShapeType", getattr(u, "ScriptingCollisionShapeType", None))
        SM_SUB.remove_collisions(mesh)
        SM_SUB.add_simple_collisions(mesh, col_enum.BOX)
    elif hasattr(u, "EditorStaticMeshLibrary"):
        set_lod_ret = u.EditorStaticMeshLibrary.set_lods(mesh, red_opts)
        u.log(f"SHIELD_SET_LODS_RET lib={set_lod_ret}")
        u.EditorStaticMeshLibrary.remove_collisions(mesh)
        u.EditorStaticMeshLibrary.add_simple_collisions(mesh, u.ScriptingCollisionShapeType.BOX)
    else:
        u.log_warning("SHIELD_NO_SM_EDITOR_API available for LOD generation")

    # Add Grip & BossFront sockets idempotently
    def ensure_socket(static_mesh, name: str, loc: tuple, rot: tuple = (0.0, 0.0, 0.0)):
        existing = static_mesh.find_socket(name)
        if existing is None:
            existing = u.StaticMeshSocket(static_mesh)
            existing.set_editor_property("socket_name", name)
            static_mesh.add_socket(existing)
        existing.set_editor_property("relative_location", u.Vector(*loc))
        existing.set_editor_property("relative_rotation", u.Rotator(*rot))
        existing.set_editor_property("relative_scale", u.Vector(1.0, 1.0, 1.0))

    boss_x = float(meta.get("boss_front_x_cm", 11.62))
    ensure_socket(mesh, "Grip", (0.0, 0.0, 0.0))
    ensure_socket(mesh, "BossFront", (boss_x, 0.0, 0.0))

    L.set_metadata_tag(mesh, "Shield.Revision", REVISION)
    L.set_metadata_tag(mesh, "Shield.AuthorSource", str(fbx_path))
    save_asset(mesh)

    reloaded_mesh = u.load_asset(f"{PKG_ROOT}/SM_WoodenBuckler")
    if not reloaded_mesh:
        raise RuntimeError("SM_WoodenBuckler readback failed")
    bounds = reloaded_mesh.get_bounding_box()
    bmin, bmax = bounds.min, bounds.max
    bsize = [round(bmax.x - bmin.x, 2), round(bmax.y - bmin.y, 2), round(bmax.z - bmin.z, 2)]
    lod_count = SM_SUB.get_lod_count(reloaded_mesh) if SM_SUB else reloaded_mesh.get_num_lods()
    lod0_verts = SM_SUB.get_number_verts(reloaded_mesh, 0) if SM_SUB else 0
    if max(bsize) < 48.0 or max(bsize) > 57.0:
        raise RuntimeError(f"SM_WoodenBuckler bounds out of expected 52.5cm (+25%) range: {bsize}")
    if bmax.x < 10.0 or bmin.x < -12.0:
        raise RuntimeError(f"SM_WoodenBuckler +X front boss / -X sculpted strap bounds mismatch: min_x={bmin.x:.2f}, max_x={bmax.x:.2f}")
    if lod_count < 3:
        raise RuntimeError(f"SM_WoodenBuckler expected >=3 LODs, got {lod_count}")
    receipt["mesh"] = dict(
        asset=reloaded_mesh.get_path_name(),
        bounds_min_cm=[round(bmin.x, 2), round(bmin.y, 2), round(bmin.z, 2)],
        bounds_max_cm=[round(bmax.x, 2), round(bmax.y, 2), round(bmax.z, 2)],
        size_cm=bsize,
        lod_count=int(lod_count),
        lod0_verts=int(lod0_verts),
        sockets=["Grip", "BossFront"],
    )
    u.log(f"SHIELD_MESH_SAVED {reloaded_mesh.get_path_name()} size={bsize} lods={lod_count}")
else:
    u.log("SHIELD_IMPORT_MODE animations-only (preserving existing verified SM_WoodenBuckler, material, and 2K PBR textures)")

# 3b. Import strap-hidden flying projectile mesh SM_WoodenBuckler_Thrown (reusing existing M_WoodenBuckler)
if IMPORT_THROWN_MESH:
    thrown_fbx = SRC_DIR / "SM_WoodenBuckler_Thrown.fbx"
    mat_existing = u.load_asset(f"{PKG_ROOT}/Materials/M_WoodenBuckler")
    if not thrown_fbx.exists():
        raise RuntimeError(f"Missing thrown FBX: {thrown_fbx}")
    if not mat_existing:
        raise RuntimeError("Missing M_WoodenBuckler material for SM_WoodenBuckler_Thrown")
    flag = "Interchange.FeatureFlags.Import.FBX"
    prior_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        def do_import_thrown(scale_factor: float):
            opt = u.FbxImportUI()
            opt.automated_import_should_detect_type = False
            opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
            opt.import_as_skeletal = False
            opt.import_mesh = True
            opt.import_animations = False
            opt.import_materials = False
            opt.import_textures = False
            sm_data = opt.static_mesh_import_data
            sm_data.combine_meshes = True
            sm_data.auto_generate_collision = False
            sm_data.generate_lightmap_u_vs = True
            sm_data.convert_scene_unit = True
            sm_data.import_uniform_scale = scale_factor
            sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
            sm_data.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
            sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
            return import_file(thrown_fbx, PKG_ROOT, "SM_WoodenBuckler_Thrown", options=opt, factory=u.FbxFactory())

        if L.does_asset_exist(f"{PKG_ROOT}/SM_WoodenBuckler_Thrown"):
            L.delete_asset(f"{PKG_ROOT}/SM_WoodenBuckler_Thrown")
        tmesh = do_import_thrown(1.0)
        tbb = tmesh.get_bounding_box()
        tspan = max(tbb.max.x - tbb.min.x, tbb.max.y - tbb.min.y, tbb.max.z - tbb.min.z)
        if tspan < 5.0:
            L.delete_asset(f"{PKG_ROOT}/SM_WoodenBuckler_Thrown")
            tmesh = do_import_thrown(100.0)
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prior_flag}")

    tslots = tmesh.get_editor_property("static_materials")
    for i, slot in enumerate(tslots):
        slot.material_interface = mat_existing
        tslots[i] = slot
    tmesh.set_editor_property("static_materials", tslots)

    tred = u.StaticMeshReductionOptions()
    tred.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0),
        u.StaticMeshReductionSettings(percent_triangles=0.55, screen_size=0.35),
        u.StaticMeshReductionSettings(percent_triangles=0.25, screen_size=0.12),
    ]
    tred.auto_compute_lod_screen_size = False
    if SM_SUB is not None:
        SM_SUB.set_lods(tmesh, tred)
        col_enum = getattr(u, "ScriptCollisionShapeType", getattr(u, "ScriptingCollisionShapeType", None))
        SM_SUB.remove_collisions(tmesh)
        SM_SUB.add_simple_collisions(tmesh, col_enum.BOX)
    L.set_metadata_tag(tmesh, "Shield.Revision", REVISION)
    L.set_metadata_tag(tmesh, "Shield.AuthorSource", str(thrown_fbx))
    save_asset(tmesh)
    trel = u.load_asset(f"{PKG_ROOT}/SM_WoodenBuckler_Thrown")
    tbb2 = trel.get_bounding_box()
    tsize = [round(tbb2.max.x - tbb2.min.x, 2), round(tbb2.max.y - tbb2.min.y, 2), round(tbb2.max.z - tbb2.min.z, 2)]
    if tbb2.min.x < 1.5 or max(tsize) < 48.0 or max(tsize) > 57.0:
        raise RuntimeError(f"SM_WoodenBuckler_Thrown bounds check failed: min=({tbb2.min.x:.2f},{tbb2.min.y:.2f},{tbb2.min.z:.2f}) size={tsize}")
    receipt["thrown_mesh"] = dict(
        asset=trel.get_path_name(),
        bounds_min_cm=[round(tbb2.min.x, 2), round(tbb2.min.y, 2), round(tbb2.min.z, 2)],
        bounds_max_cm=[round(tbb2.max.x, 2), round(tbb2.max.y, 2), round(tbb2.max.z, 2)],
        size_cm=tsize,
        lod_count=int(SM_SUB.get_lod_count(trel) if SM_SUB else trel.get_num_lods()),
    )
    u.log(f"SHIELD_THROWN_MESH_SAVED {trel.get_path_name()} minX={tbb2.min.x:.2f} size={tsize}")

# 4. Import all 6 120 fps 1P Shield Animations on shared Manny arms skeleton
arms = u.load_asset(ARMS_PATH)
skeleton = u.load_asset(SKELETON_PATH)
if not arms or not skeleton:
    raise RuntimeError("Shared sword arms or skeleton missing")

anim_dest = f"{PKG_ROOT}/Animations"
for clip in CLIP_NAMES:
    src = CLIPS_DIR / f"{clip}.json"
    if not src.exists():
        raise RuntimeError(f"Missing authored clip JSON: {src}")
    data = json.loads(src.read_text("utf-8"))
    name = f"A_Shield_{clip}"
    path = f"{anim_dest}/{name}"
    seq = u.load_asset(path)
    if not seq:
        factory = u.AnimSequenceFactory()
        factory.set_editor_property("target_skeleton", skeleton)
        factory.set_editor_property("preview_skeletal_mesh", arms)
        seq = A.create_asset(name, anim_dest, u.AnimSequence, factory)
        if not seq:
            raise RuntimeError(f"Cannot create AnimSequence {path}")
    authored_rate = u.FrameRate(numerator=int(data["fps"]), denominator=1)
    seq.get_editor_property("platform_target_frame_rate").set_editor_property("default", authored_rate)
    controller = seq.get_editor_property("controller")
    if controller is None:
        controller = u.AnimDataController()
        controller.set_model(seq.get_editor_property("data_model_interface"))
    frames = data["frames"]
    controller.open_bracket(f"Shield {clip}", False)
    try:
        controller.remove_all_bone_tracks(False)
        controller.set_frame_rate(authored_rate, False)
        controller.set_number_of_frames(u.FrameNumber(value=len(frames) - 1), False)
        for bone in data["bones"]:
            if not controller.add_bone_curve(bone, False):
                raise RuntimeError(f"Cannot add bone track {bone}")
            keys = [f[bone] for f in frames]
            ok = controller.set_bone_track_keys(
                bone,
                [u.Vector(*k[0]) for k in keys],
                [u.Quat(k[1][1], k[1][2], k[1][3], k[1][0]) for k in keys],
                [u.Vector(*k[2]) for k in keys],
                False,
            )
            if not ok:
                raise RuntimeError(f"Cannot key bone track {bone}")
    finally:
        controller.close_bracket(False)
    seq.set_preview_skeletal_mesh(arms)
    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", False)
    L.set_metadata_tag(seq, "Shield.AuthorSource", str(src))
    L.set_metadata_tag(seq, "Shield.Revision", REVISION)
    if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
        raise RuntimeError(f"Cannot finalize animation {path}")
    save_asset(seq)
    reloaded = u.load_asset(path)
    expected_sec = (len(frames) - 1) / float(data["fps"])
    if not reloaded or abs(reloaded.get_play_length() - expected_sec) > 0.01:
        raise RuntimeError(f"Animation readback failed for {path}: got {reloaded.get_play_length() if reloaded else None} vs {expected_sec}")
    receipt["animations"][path] = dict(
        frames=len(frames),
        fps=int(data["fps"]),
        seconds=round(expected_sec, 4),
        play_length=round(float(reloaded.get_play_length()), 4),
        hold_start=float(data.get("hold_start", 0.0)),
        loop=bool(data["loop"]),
    )
    u.log(f"SHIELD_ANIM_SAVED {path} {reloaded.get_play_length():.3f}s")

receipt["complete"] = True
(RECEIPT_DIR / "import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log(f"SHIELD_ALL_ASSETS_IMPORTED total={len(receipt['assets'])}")
