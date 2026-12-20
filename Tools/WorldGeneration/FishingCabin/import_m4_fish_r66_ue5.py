"""Isolated Stage UE 5.8 SkeletalMesh + 4x 60fps AnimSequence Importer, 4-LOD Generator,
D3D12 Multi-Pose Verification & Atomic Publisher for M4 Emerald Lake River Trout (`FishingCabin-R66`).

Imports cleanly into `/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/`:
  - Textures4K/T_FC_RiverTrout_{BC, N_DX, ORM}     (4096x4096, VT=False)
  - Materials/M_FC_Fish_4KPBR                      (SM6 0-error, UsedWithSkeletalMesh=True, Wet/DrySalt params)
  - Materials/MI_FC_RiverTrout_Fresh_4K            (fresh wet iridescent river trout)
  - SK_FC_RiverTrout                               (19 bones, 46cm real scale, 4-LOD SkeletalMesh)
  - SK_FC_RiverTrout_Skeleton                      (19 anatomical bones)
  - Animations/AS_FC_RiverTrout_SwimIdle           (120f @ 60fps = 2.00s seamless loop)
  - Animations/AS_FC_RiverTrout_SwimFast           ( 48f @ 60fps = 0.80s seamless loop)
  - Animations/AS_FC_RiverTrout_HookStruggle       ( 72f @ 60fps = 1.20s seamless loop)
  - Animations/AS_FC_RiverTrout_LandFlop           ( 96f @ 60fps = 1.60s seamless loop)
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = Path("F:/FPSGAMEData/Content")
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/FishingCabin-R66")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R5_M4Fish_RigAnim_20261218")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

R5_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R5_M4Fish_RigAnim_20261218")
R5_TEX = R5_ROOT / "Textures4K"
R5_MANIFEST = R5_ROOT / "m4_fish_rig_anim_manifest.json"

FISH_ROOT = "/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish"
FISH_TEX = f"{FISH_ROOT}/Textures4K"
FISH_MATS = f"{FISH_ROOT}/Materials"
FISH_ANIMS = f"{FISH_ROOT}/Animations"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_reparse_point(p: Path) -> bool:
    return p.exists() and bool(os.lstat(p).st_file_attributes & 0x400)


def remove_junction_or_tree(p: Path):
    if not p.exists() and not p.is_symlink():
        return
    if is_reparse_point(p) or p.is_symlink():
        subprocess.run(["cmd", "/c", "rmdir", str(p)], check=True)
    elif p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()


def make_junction(dst: Path, target: Path):
    if dst.exists() or dst.is_symlink():
        remove_junction_or_tree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(target)], check=True, stdout=subprocess.DEVNULL)


def check_no_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id"],
        capture_output=True, text=True, check=False,
    )
    if res.stdout.strip():
        raise RuntimeError(f"UnrealEditor.exe is running (PIDs: {res.stdout.strip()}); close it before publish!")


def setup_stage():
    """Create clean isolated Stage where ONLY Content/ForestPathStudy/VillageRegion/FishingCabin/ is writable!"""
    BATCH.mkdir(parents=True, exist_ok=True)
    REVIEWS.mkdir(parents=True, exist_ok=True)
    STAGE.mkdir(parents=True, exist_ok=True)

    for d in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
        make_junction(STAGE / d, PROJECT / d)
    for d in ("Intermediate", "Saved"):
        (STAGE / d).mkdir(exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")

    sc = STAGE / "Content"
    pc = FORMAL_CONTENT
    sc.mkdir(exist_ok=True)

    for entry in pc.iterdir():
        if entry.name == "ForestPathStudy":
            continue
        dst = sc / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    fps_s, fps_p = sc / "ForestPathStudy", pc / "ForestPathStudy"
    if is_reparse_point(fps_s):
        remove_junction_or_tree(fps_s)
    fps_s.mkdir(exist_ok=True)
    for entry in fps_p.iterdir():
        if entry.name == "VillageRegion":
            continue
        dst = fps_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    vr_s, vr_p = fps_s / "VillageRegion", fps_p / "VillageRegion"
    if is_reparse_point(vr_s):
        remove_junction_or_tree(vr_s)
    vr_s.mkdir(exist_ok=True)
    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.name == "FishingCabin":
            if dst.exists() or dst.is_symlink():
                remove_junction_or_tree(dst)
            shutil.copytree(entry, dst)
        elif entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    fc_dir = vr_s / "FishingCabin"
    if is_reparse_point(fc_dir) or not fc_dir.is_dir():
        raise RuntimeError(f"SAFETY ABORT: FishingCabin writable dir invalid: {fc_dir}")
    print(f"FISHING_CABIN_R66_STAGE_READY: {STAGE} | writable={fc_dir}")


def run_ue_import_and_qa():
    import unreal as u

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    ed = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)

    manifest = json.loads(R5_MANIFEST.read_text(encoding="utf-8"))

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    for d in (FISH_ROOT, FISH_TEX, FISH_MATS, FISH_ANIMS):
        lib.make_directory(d)

    # -------------------------------------------------------------------------
    # 1. IMPORT 3x 4096x4096 FULL-PBR FISH TEXTURES (NON-VT)
    # -------------------------------------------------------------------------
    k = u.TextureCompressionSettings
    tex_specs = [
        ("BC",   R5_TEX / "T_FC_RiverTrout_BC.png",   "T_FC_RiverTrout_BC",   True,  k.TC_DEFAULT),
        ("N_DX", R5_TEX / "T_FC_RiverTrout_N_DX.png", "T_FC_RiverTrout_N_DX", False, k.TC_NORMALMAP),
        ("ORM",  R5_TEX / "T_FC_RiverTrout_ORM.png",  "T_FC_RiverTrout_ORM",  False, k.TC_MASKS),
    ]
    tasks = []
    for _, src_png, dest_nm, _, _ in tex_specs:
        if not src_png.is_file():
            raise FileNotFoundError(f"Missing 4K fish texture: {src_png}")
        t = u.AssetImportTask()
        t.filename = str(src_png)
        t.destination_path = FISH_TEX
        t.destination_name = dest_nm
        t.replace_existing = True
        t.automated = True
        tasks.append(t)
    tools.import_asset_tasks(tasks)

    tex_objs = {}
    for key, _, dest_nm, is_srgb, comp in tex_specs:
        tx = require(f"{FISH_TEX}/{dest_nm}")
        tx.modify()
        tx.set_editor_property("virtual_texture_streaming", False)
        tx.set_editor_property("srgb", is_srgb)
        tx.set_editor_property("compression_settings", comp)
        tx.set_editor_property("never_stream", False)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
        save_asset(tx)
        if bool(tx.get_editor_property("virtual_texture_streaming")):
            raise RuntimeError(f"VT still enabled on {dest_nm}!")
        tex_objs[key] = tx
        u.log(f"[FISH-R66-TEX] {dest_nm} ({tx.blueprint_get_size_x()}x{tx.blueprint_get_size_y()}) sRGB={is_srgb}")

    # -------------------------------------------------------------------------
    # 2. AUTHOR DEDICATED SM6 0-ERROR `M_FC_Fish_4KPBR` (UsedWithSkeletalMesh=True!)
    #    Supports both wet fresh iridescent fish & future dehydrated salted fish!
    # -------------------------------------------------------------------------
    master_path = f"{FISH_MATS}/M_FC_Fish_4KPBR"
    mat = u.load_asset(master_path) if lib.does_asset_exist(master_path) else tools.create_asset(
        "M_FC_Fish_4KPBR", FISH_MATS, u.Material, u.MaterialFactoryNew()
    )
    mat.modify()
    mat.set_editor_property("enable_tessellation", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    ed.delete_all_material_expressions(mat)

    def ex(cls, x, y):
        return ed.create_material_expression(mat, cls, x, y)

    uv = ex(u.MaterialExpressionTextureCoordinate, -1120, 80)

    bc_n = ex(u.MaterialExpressionTextureSampleParameter2D, -860, -240)
    bc_n.set_editor_property("parameter_name", "BC")
    bc_n.set_editor_property("texture", tex_objs["BC"])
    bc_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    ed.connect_material_expressions(uv, "", bc_n, "UVs")

    n_n = ex(u.MaterialExpressionTextureSampleParameter2D, -860, 40)
    n_n.set_editor_property("parameter_name", "NormalDX")
    n_n.set_editor_property("texture", tex_objs["N_DX"])
    n_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(uv, "", n_n, "UVs")

    orm_n = ex(u.MaterialExpressionTextureSampleParameter2D, -860, 320)
    orm_n.set_editor_property("parameter_name", "ORM")
    orm_n.set_editor_property("texture", tex_objs["ORM"])
    orm_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(uv, "", orm_n, "UVs")

    tint_p = ex(u.MaterialExpressionVectorParameter, -600, -340)
    tint_p.set_editor_property("parameter_name", "BaseTint")
    tint_p.set_editor_property("default_value", u.LinearColor(1.0, 1.0, 1.0, 1.0))

    nstr_p = ex(u.MaterialExpressionScalarParameter, -600, 110)
    nstr_p.set_editor_property("parameter_name", "NormalStrength")
    nstr_p.set_editor_property("default_value", 1.10)

    rmul_p = ex(u.MaterialExpressionScalarParameter, -600, 320)
    rmul_p.set_editor_property("parameter_name", "RoughnessMul")
    rmul_p.set_editor_property("default_value", 1.0)

    rbias_p = ex(u.MaterialExpressionScalarParameter, -600, 400)
    rbias_p.set_editor_property("parameter_name", "RoughnessBias")
    rbias_p.set_editor_property("default_value", 0.0)

    spec_p = ex(u.MaterialExpressionScalarParameter, -600, 480)
    spec_p.set_editor_property("parameter_name", "WetSpecular")
    spec_p.set_editor_property("default_value", 0.62)

    # 100% Native Zero-Error SM6 Material Graph (BC*BaseTint, ORM R=AO/G=Rough*RMul+RBias/B=Metal, NormalDX, WetSpecular)
    mul_bc = ex(u.MaterialExpressionMultiply, -480, -240)
    ed.connect_material_expressions(bc_n, "RGB", mul_bc, "A")
    ed.connect_material_expressions(tint_p, "", mul_bc, "B")

    mul_r = ex(u.MaterialExpressionMultiply, -520, 320)
    ed.connect_material_expressions(orm_n, "G", mul_r, "A")
    ed.connect_material_expressions(rmul_p, "", mul_r, "B")

    add_r = ex(u.MaterialExpressionAdd, -360, 340)
    ed.connect_material_expressions(mul_r, "", add_r, "A")
    ed.connect_material_expressions(rbias_p, "", add_r, "B")

    clp_r = ex(u.MaterialExpressionClamp, -200, 340)
    clp_r.set_editor_property("min_default", 0.12)
    clp_r.set_editor_property("max_default", 0.96)
    ed.connect_material_expressions(add_r, "", clp_r, "")

    ed.connect_material_property(mul_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(orm_n, "B", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(clp_r, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(orm_n, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(spec_p, "", u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(n_n, "RGB", u.MaterialProperty.MP_NORMAL)

    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_FC_Fish_4KPBR SM6 compile failed: {errs}")
    save_asset(mat)
    st = ed.get_statistics(mat)
    ps_cnt = int(st.get_editor_property("num_pixel_shader_instructions"))
    u.log(f"[FISH-R66-MAT] Compiled native M_FC_Fish_4KPBR (UsedWithSkeletalMesh=True, PS={ps_cnt}, SM6_ERR=0)")

    mi_path = f"{FISH_MATS}/MI_FC_RiverTrout_Fresh_4K"
    mi_fresh = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
        "MI_FC_RiverTrout_Fresh_4K", FISH_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    mi_fresh.modify()
    ed.set_material_instance_parent(mi_fresh, mat)
    ed.set_material_instance_texture_parameter_value(mi_fresh, "BC", tex_objs["BC"])
    ed.set_material_instance_texture_parameter_value(mi_fresh, "NormalDX", tex_objs["N_DX"])
    ed.set_material_instance_texture_parameter_value(mi_fresh, "ORM", tex_objs["ORM"])
    ed.set_material_instance_scalar_parameter_value(mi_fresh, "RoughnessMul", 0.92)
    ed.set_material_instance_scalar_parameter_value(mi_fresh, "WetSpecular", 0.65)
    ed.update_material_instance(mi_fresh)
    save_asset(mi_fresh)

    # -------------------------------------------------------------------------
    # 3. IMPORT SKELETAL MESH (`SK_FC_RiverTrout`) + SKELETON + GENERATE 4 LODs!
    # -------------------------------------------------------------------------
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = True
    sdata = opts.skeletal_mesh_import_data
    sdata.convert_scene = True
    sdata.convert_scene_unit = True
    sdata.import_uniform_scale = 1.0
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = manifest["skeletal_fbx"]
    task.destination_path = FISH_ROOT
    task.destination_name = "SK_FC_RiverTrout"
    task.replace_existing = True
    task.automated = True
    task.options = opts
    task.factory = u.FbxFactory()
    tools.import_asset_tasks([task])

    sk = require(f"{FISH_ROOT}/SK_FC_RiverTrout")
    sk.modify()
    # FSkeletalMaterial is a USTRUCT value type in UE Python -> build new list explicitly and assert post-save!
    new_mats = []
    for old_m in sk.get_editor_property("materials"):
        sm_entry = u.SkeletalMaterial()
        sm_entry.set_editor_property("material_interface", mi_fresh)
        sm_entry.set_editor_property("material_slot_name", old_m.get_editor_property("material_slot_name"))
        new_mats.append(sm_entry)
    sk.set_editor_property("materials", new_mats)

    lod_ok = sk.regenerate_lod(4, True, False)
    save_asset(sk)

    # Hard post-save verification that MI_FC_RiverTrout_Fresh_4K is ACTUALLY bound on slot 0!
    bound_mat = sk.get_editor_property("materials")[0].get_editor_property("material_interface")
    if not bound_mat or bound_mat.get_name() != "MI_FC_RiverTrout_Fresh_4K":
        raise RuntimeError(f"MATERIAL SLOT BIND FAILED on SK_FC_RiverTrout! got={bound_mat}")
    u.log(f"[FISH-R66-SK-MAT] Verified slot 0 bound -> {bound_mat.get_path_name()}")

    skel = sk.get_editor_property("skeleton")
    save_asset(skel)
    phys = sk.get_editor_property("physics_asset")
    if phys:
        save_asset(phys)

    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    num_lods = sk_sub.get_lod_count(sk) if sk_sub else 1
    bb = sk.get_bounds()
    u.log(
        f"[FISH-R66-SK] SK_FC_RiverTrout | skeleton={skel.get_name()} | lods={num_lods} (regen={lod_ok}) "
        f"| extent=({bb.box_extent.x*2:.1f}x{bb.box_extent.y*2:.1f}x{bb.box_extent.z*2:.1f}) cm"
    )

    def fix_root_units(clip, mesh):
        eval_opts = u.AnimPoseEvaluationOptions()
        eval_opts.set_editor_property("evaluation_type", u.AnimDataEvalType.SOURCE)
        eval_opts.set_editor_property("optional_skeletal_mesh", mesh)
        pose0 = u.AnimPoseExtensions.get_anim_pose_at_time(clip, 0.0, eval_opts)
        root_bn = u.AnimPoseExtensions.get_bone_names(pose0)[0]
        ref_t = u.AnimPoseExtensions.get_ref_bone_pose(pose0, root_bn, u.AnimPoseSpaces.LOCAL)
        cur_t = u.AnimPoseExtensions.get_bone_pose(pose0, root_bn, u.AnimPoseSpaces.LOCAL)
        target = [ref_t.scale3d.x, ref_t.scale3d.y, ref_t.scale3d.z]
        prev = [cur_t.scale3d.x, cur_t.scale3d.y, cur_t.scale3d.z]
        changed = max(abs(a - b) for a, b in zip(target, prev)) > 1e-4
        if changed:
            count = clip.get_editor_property("data_model_interface").get_number_of_keys()
            positions, rotations, scales = [], [], []
            for i in range(count):
                p_i = u.AnimPoseExtensions.get_anim_pose_at_time(clip, clip.get_play_length() * i / max(1, count - 1), eval_opts)
                v_i = u.AnimPoseExtensions.get_bone_pose(p_i, root_bn, u.AnimPoseSpaces.LOCAL)
                positions.append(v_i.translation)
                rotations.append(v_i.rotation)
                scales.append(u.Vector(*target))
            ctrl = clip.get_editor_property("controller")
            ctrl.open_bracket("Match RiverTrout FBX bind units", False)
            try:
                ctrl.set_bone_track_keys(root_bn, positions, rotations, scales, False)
            finally:
                ctrl.close_bracket(False)
        return changed

    # -------------------------------------------------------------------------
    # 4. IMPORT ALL 4 60FPS ANIMATION SEQUENCES BOUND TO `SK_FC_RiverTrout_Skeleton`
    # -------------------------------------------------------------------------
    anim_audit = {}
    for aname, ainfo in manifest["animations"].items():
        a_opts = u.FbxImportUI()
        a_opts.automated_import_should_detect_type = False
        a_opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        a_opts.import_mesh = False
        a_opts.import_as_skeletal = True
        a_opts.import_animations = True
        a_opts.import_materials = False
        a_opts.import_textures = False
        a_opts.skeleton = skel
        adata = a_opts.anim_sequence_import_data
        adata.convert_scene = True
        adata.convert_scene_unit = True
        adata.import_uniform_scale = 1.0
        adata.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        adata.set_editor_property("use_default_sample_rate", False)
        adata.set_editor_property("custom_sample_rate", 60)

        atask = u.AssetImportTask()
        atask.filename = ainfo["fbx"]
        atask.destination_path = FISH_ANIMS
        atask.destination_name = aname
        atask.replace_existing = True
        atask.automated = True
        atask.options = a_opts
        atask.factory = u.FbxFactory()
        tools.import_asset_tasks([atask])

        aseq = require(f"{FISH_ANIMS}/{aname}")
        aseq.set_preview_skeletal_mesh(sk)
        unit_fixed = fix_root_units(aseq, sk)
        save_asset(aseq)
        play_len = float(aseq.get_play_length())
        num_frames = int(aseq.get_editor_property("data_model_interface").get_number_of_keys())
        anim_audit[aname] = {
            "asset_path": f"{FISH_ANIMS}/{aname}",
            "play_length_sec": round(play_len, 4),
            "sampled_keys": num_frames,
            "expected_sec": ainfo["duration_sec"],
            "root_unit_fixed": unit_fixed,
            "pass": (play_len > 0.5 and abs(play_len - ainfo["duration_sec"]) < 0.08),
        }
        u.log(f"[FISH-R66-ANIM] {aname:32s} | len={play_len:.3f}s (exp={ainfo['duration_sec']:.2f}s) | keys={num_frames} | unit_fix={unit_fixed} | pass={anim_audit[aname]['pass']}")

    # -------------------------------------------------------------------------
    # 5. LIVE UE 5.8 D3D12 SM6 MULTI-POSE SHOWCASE VERIFICATION!
    #    Spawns 4 SK_FC_RiverTrout SkeletalMeshActors playing distinct poses side-by-side!
    # -------------------------------------------------------------------------
    tmp_world = save_utils.new_blank_map(False)
    # Calibrated balanced daylight studio lighting (zero overexposure!)
    dl = actors_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 200), u.Rotator(pitch=-52.0, yaw=-35.0, roll=0.0))
    dl.get_component_by_class(u.DirectionalLightComponent).set_intensity(3.8)
    sl = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 200))
    slc = sl.get_component_by_class(u.SkyLightComponent)
    slc.set_editor_property("real_time_capture", False)
    slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    slc.set_intensity(1.6)
    slc.recapture_sky()

    pose_showcase = [
        ("Fish_SwimIdle",     f"{FISH_ANIMS}/AS_FC_RiverTrout_SwimIdle",     0.25, u.Vector(0.0, -54.0, 28.0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)),
        ("Fish_SwimFast",     f"{FISH_ANIMS}/AS_FC_RiverTrout_SwimFast",     0.12, u.Vector(0.0, -18.0, 28.0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)),
        ("Fish_HookStruggle", f"{FISH_ANIMS}/AS_FC_RiverTrout_HookStruggle", 0.24, u.Vector(0.0,  18.0, 28.0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)),
        ("Fish_LandFlop",     f"{FISH_ANIMS}/AS_FC_RiverTrout_LandFlop",     0.38, u.Vector(0.0,  54.0, 24.0), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0)),
    ]
    for lbl, apath, t_pos, loc, rot in pose_showcase:
        fa = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, loc, rot)
        fa.set_actor_label(lbl)
        smc = fa.skeletal_mesh_component
        smc.set_skeletal_mesh_asset(sk)
        smc.set_material(0, mi_fresh)
        aseq = require(apath)
        smc.override_animation_data(aseq, False, False, float(t_pos), 1.0)
        smc.set_forced_lod(1)
        smc.set_update_animation_in_editor(True)

    u.SystemLibrary.execute_console_command(tmp_world, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(tmp_world, "r.Streaming.FullyLoadUsedTextures 1")
    u.ForestVillageRegion.flush_all_shader_compilation()

    shots_dir = REVIEWS / "UE5_D3D12"
    shots_dir.mkdir(parents=True, exist_ok=True)
    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(90, 0, 120))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.set_editor_property("always_persist_rendering_state", True)
    rt = u.RenderingLibrary.create_render_target2d(tmp_world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt
    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.0)
    cc.set_editor_property("post_process_settings", pp)

    # Warm capture once, flush SkeletalMesh SM6 shader permutation, then shoot final crisp frames!
    cap.set_actor_location(u.Vector(38.0, 0.0, 148.0), False, True)
    cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(u.Vector(38.0, 0.0, 148.0), u.Vector(0.0, 0.0, 26.0)), False)
    cc.fov_angle = 58.0
    cc.capture_scene()
    u.ForestVillageRegion.flush_all_shader_compilation()

    for fname, loc, tgt, fov in [
        ("01_UE5_D3D12_All4Poses_Top3Q.png", u.Vector(38.0, 0.0, 148.0), u.Vector(0.0, 0.0, 26.0), 58.0),
        ("02_UE5_D3D12_All4Poses_Front3Q.png", u.Vector(115.0, -35.0, 62.0), u.Vector(0.0, 0.0, 28.0), 56.0),
    ]:
        cap.set_actor_location(loc, False, True)
        cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(loc, tgt), False)
        cc.fov_angle = fov
        for _ in range(6):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(tmp_world, rt, str(shots_dir), fname)

    all_anim_ok = all(v["pass"] for v in anim_audit.values())
    audit = {
        "batch": "FishingCabin-R66",
        "skeletal_mesh": f"{FISH_ROOT}/SK_FC_RiverTrout",
        "skeleton": skel.get_path_name(),
        "material_master": master_path,
        "material_instance": mi_path,
        "lods": num_lods,
        "bounds_extent_cm": [round(bb.box_extent.x * 2, 2), round(bb.box_extent.y * 2, 2), round(bb.box_extent.z * 2, 2)],
        "animations": anim_audit,
        "all_gates_clear": bool(all_anim_ok and num_lods >= 4),
    }
    (BATCH / "fishing-cabin-r66-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R66_IMPORT_DONE: all_gates_clear={audit['all_gates_clear']} lods={num_lods} anims={len(anim_audit)}", flush=True)


def publish_stage():
    check_no_editor()
    audit_path = BATCH / "fishing-cabin-r66-audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear", False):
        raise RuntimeError(f"Refusing to publish: R66 audit not clear: {audit}")

    sc = STAGE / "Content"
    fish_s = sc / "ForestPathStudy/VillageRegion/FishingCabin/Fish"
    rel_list = sorted(
        str(f.relative_to(sc)).replace("\\", "/")
        for f in fish_s.rglob("*")
        if f.is_file() and f.suffix in (".uasset", ".umap")
    )

    records = []
    rb_lines = [
        "# Rollback FishingCabin-R66 (exact SHA-256 pre-publish restore of FishingCabin/Fish/)",
        "$ErrorActionPreference = 'Stop'",
    ]
    for rel in rel_list:
        src = sc / rel
        dst = FORMAL_CONTENT / rel
        bak = BEFORE / rel
        before_sha = sha256(dst) if dst.is_file() else None
        src_sha = sha256(src)
        if before_sha == src_sha:
            continue
        if dst.is_file():
            if not bak.is_file():
                bak.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bak)
            rb_lines.append(f"Copy-Item -LiteralPath '{bak}' -Destination '{dst}' -Force")
        else:
            rb_lines.append(f"if (Test-Path -LiteralPath '{dst}') {{ Remove-Item -LiteralPath '{dst}' -Force }}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if sha256(dst) != src_sha:
            raise RuntimeError(f"SHA-256 mismatch: {rel}")
        records.append({
            "rel_path": rel,
            "size_bytes": dst.stat().st_size,
            "before_sha256": before_sha,
            "after_sha256": src_sha,
        })

    rb_path = BATCH / "rollback_fishing_cabin_r66.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")
    receipt = {
        "batch": "FishingCabin-R66",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "audit_all_clear": True,
        "published_count": len(records),
        "rollback_script": str(rb_path),
        "published_files": records,
    }
    (BATCH / "published.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R66_PUBLISHED: {len(records)} assets -> {BATCH / 'published.json'}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_import_and_qa()
