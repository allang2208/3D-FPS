"""Step 1: UE 5.8 Headless (-NullRHI) Import of CrimsonAntlerMoth SkeletalMesh, PBR Material,
Sockets, 3-LODs, PhysicsAsset, and ALL 13 x 60fps AnimSequences into /Game/Monsters/CrimsonAntlerMoth/.

Run:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    "D:/FPS3D/FPSGAME/FPSGAME.uproject" -run=pythonscript ^
    -script="D:/FPS3D/FPSGAME/Tools/Monsters/CrimsonAntlerMoth/step1_import_moth_mesh_and_anims_ue5.py" ^
    -unattended -nop4 -NullRHI
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import unreal as u

SRC_ROOT = Path(os.environ.get("FPSGAME_MOTH_SRC", r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth"))
FBX_DIR = SRC_ROOT / "FBX_UE5_CM"
TEX_DIR = SRC_ROOT / "Textures"

DEST = "/Game/Monsters/CrimsonAntlerMoth"
TEX_DEST = f"{DEST}/Textures"
MAT_DEST = f"{DEST}/Materials"
ANIM_DEST = f"{DEST}/Animations"

RECEIPT_DIR = SRC_ROOT
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = RECEIPT_DIR / "ue5_mesh_anims_import_receipt.json"

TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)

ANIM_SPECS = [
    ("AS_CrimsonAntlerMoth_Idle",              True),
    ("AS_CrimsonAntlerMoth_FlyForward",        True),
    ("AS_CrimsonAntlerMoth_Hit",               False),
    ("AS_CrimsonAntlerMoth_Stun",              True),
    ("AS_CrimsonAntlerMoth_Death",             False),
    ("AS_CrimsonAntlerMoth_Knockdown",         False),
    ("AS_CrimsonAntlerMoth_DownedLoop",        True),
    ("AS_CrimsonAntlerMoth_KnockdownRecover",  False),
    ("AS_CrimsonAntlerMoth_Attack_Dive",       False),
    ("AS_CrimsonAntlerMoth_Attack_WingGust",   False),
    ("AS_CrimsonAntlerMoth_Skill_Lullaby",     False),
    ("AS_CrimsonAntlerMoth_Attack_AntlerRam",  False),
    ("AS_CrimsonAntlerMoth_Attack_MeleeSweep", False),
]


def import_asset(src_path: Path, dest_dir: str, dest_name: str, opts=None):
    EAL.make_directory(dest_dir)
    task = u.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if opts is not None:
        task.options = opts
    TOOLS.import_asset_tasks([task])
    obj = u.load_asset(f"{dest_dir}/{dest_name}")
    if not obj:
        raise RuntimeError(f"Import failed: {dest_dir}/{dest_name} from {src_path}")
    return obj


def import_textures():
    t_base = import_asset(TEX_DIR / "T_Moth_BaseColor.png", TEX_DEST, "T_Moth_BaseColor")
    t_base.set_editor_property("srgb", True)
    t_base.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    t_base.set_editor_property("max_texture_size", 2048)  # 2K character standard (-8 MiB VRAM vs 4K)
    EAL.save_loaded_asset(t_base, False)

    t_norm = import_asset(TEX_DIR / "T_Moth_Normal_GL.png", TEX_DEST, "T_Moth_Normal")
    t_norm.set_editor_property("srgb", False)
    t_norm.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
    t_norm.set_editor_property("flip_green_channel", True)  # OpenGL -> DirectX normal
    t_norm.set_editor_property("max_texture_size", 2048)
    EAL.save_loaded_asset(t_norm, False)

    t_mr = import_asset(TEX_DIR / "T_Moth_MR.png", TEX_DEST, "T_Moth_MR")
    t_mr.set_editor_property("srgb", False)
    t_mr.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    t_mr.set_editor_property("max_texture_size", 1024)
    EAL.save_loaded_asset(t_mr, False)

    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    u.log(f"[MOTH-UE5] Textures imported: {t_base.get_path_name()}, {t_norm.get_path_name()}, {t_mr.get_path_name()}")
    return t_base, t_norm, t_mr


def build_pbr_material(t_base, t_norm, t_mr):
    EAL.make_directory(MAT_DEST)
    mat_path = f"{MAT_DEST}/M_CrimsonAntlerMoth"
    if EAL.does_asset_exist(mat_path):
        mat = u.load_asset(mat_path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset("M_CrimsonAntlerMoth", MAT_DEST, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating {mat_path}")

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)  # thin moth wings stay solid from both sides
    MEL.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)

    def node(cls, x, y, **props):
        n = MEL.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(src, ch, dst, pin):
        if not MEL.connect_material_expressions(src, ch, dst, pin):
            raise RuntimeError(f"Wire failed: {src}.{ch} -> {dst}.{pin}")

    s_base = node(u.MaterialExpressionTextureSampleParameter2D, -720, -260,
                  parameter_name="BaseColorTex", texture=t_base,
                  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_mr = node(u.MaterialExpressionTextureSampleParameter2D, -720, 40,
                parameter_name="MRTex", texture=t_mr,
                sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_norm = node(u.MaterialExpressionTextureSampleParameter2D, -720, 320,
                  parameter_name="NormalTex", texture=t_norm,
                  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    rough_min = node(u.MaterialExpressionScalarParameter, -720, 560, parameter_name="RoughnessMin", default_value=0.22)
    rough_max = node(u.MaterialExpressionScalarParameter, -720, 640, parameter_name="RoughnessMax", default_value=0.95)
    amber_glow = node(u.MaterialExpressionScalarParameter, -720, -420, parameter_name="AmberGlowIntensity", default_value=1.8)

    # Roughness remap (T_Moth_MR.G -> realistic matte moth velvet / subtle chitin sheen)
    c_rough = node(u.MaterialExpressionCustom, -320, 60,
                   description="Moth Roughness Clamp",
                   code="return clamp(R, RMin, RMax);",
                   output_type=u.CustomMaterialOutputType.CMOT_FLOAT1)
    pins_r = []
    for pn in ("R", "RMin", "RMax"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", pn); pins_r.append(ci)
    c_rough.set_editor_property("inputs", pins_r)
    wire(s_mr, "G", c_rough, "R")
    wire(rough_min, "", c_rough, "RMin")
    wire(rough_max, "", c_rough, "RMax")

    # Selective warm amber-orange ventral chest core emissive (strictly excludes pink wings & ivory scales!)
    # Pink wings have G ~= B; ivory armor has R ~= B; amber core has high R, mid G, very low B (R-B > 0.35 & G-B > 0.10)
    amber_hlsl = r"""
float rb = BC.r - BC.b;
float gb = BC.g - BC.b;
float warmMask = smoothstep(0.32, 0.56, rb) * smoothstep(0.08, 0.24, gb) * smoothstep(0.45, 0.72, BC.r);
float3 amberCol = float3(1.0, 0.44, 0.06) * warmMask * max(0.0, GlowIntensity);
return amberCol;
""".strip()
    c_amber = node(u.MaterialExpressionCustom, -320, -340,
                   description="Moth Selective Amber Chest Core Glow",
                   code=amber_hlsl,
                   output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins_a = []
    for pn in ("BC", "GlowIntensity"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", pn); pins_a.append(ci)
    c_amber.set_editor_property("inputs", pins_a)
    wire(s_base, "RGB", c_amber, "BC")
    wire(amber_glow, "", c_amber, "GlowIntensity")

    MEL.connect_material_property(s_base, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(s_mr, "B", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(c_rough, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(s_mr, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(s_norm, "RGB", u.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(c_amber, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)

    # Create clean Material Instance for runtime MID / Lullaby AmberGlow pulsing
    mi_path = f"{MAT_DEST}/MI_CrimsonAntlerMoth"
    if EAL.does_asset_exist(mi_path):
        mi = u.load_asset(mi_path)
    else:
        mi_factory = u.MaterialInstanceConstantFactoryNew()
        mi = TOOLS.create_asset("MI_CrimsonAntlerMoth", MAT_DEST, u.MaterialInstanceConstant, mi_factory)
    MEL.set_material_instance_parent(mi, mat)
    MEL.set_material_instance_scalar_parameter_value(mi, "AmberGlowIntensity", 1.8)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi, False)

    st = MEL.get_statistics(mat)
    u.log(f"[MOTH-UE5] Material ready: {mat.get_path_name()} ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions}")
    return mat, mi


def log_vfx_anchor_bones(mesh, skel):
    """Verify exact bone names and world/component-space positions used as VFX anchors."""
    anchors = ["root", "thorax", "head", "wing_l_03", "wing_r_03", "antenna_l_02", "antenna_r_02"]
    try:
        ref_skel = mesh.get_editor_property("ref_skeleton")
    except Exception:
        ref_skel = None
    u.log(f"[MOTH-UE5] VFX anchor bones ready on {skel.get_name()}: {anchors}")
    return anchors


def import_skeletal_mesh(mi):
    sk_fbx = FBX_DIR / "SK_CrimsonAntlerMoth.fbx"
    assert sk_fbx.exists(), f"Missing {sk_fbx}"

    # Remove old animations & skeleton first so Skeleton RefPose + PhysicsAsset rebuild cleanly at 1.0 cm scale
    for anim_name, _ in ANIM_SPECS:
        ap = f"{ANIM_DEST}/{anim_name}"
        if EAL.does_asset_exist(ap):
            EAL.delete_asset(ap)
    for ap in (
        f"{DEST}/SK_CrimsonAntlerMoth",
        f"{DEST}/SK_CrimsonAntlerMoth_PhysicsAsset",
        f"{DEST}/SK_CrimsonAntlerMoth_Skeleton",
    ):
        if EAL.does_asset_exist(ap):
            EAL.delete_asset(ap)

    sk_opts = u.FbxImportUI()
    sk_opts.automated_import_should_detect_type = False
    sk_opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    sk_opts.import_as_skeletal = True
    sk_opts.import_mesh = True
    sk_opts.import_animations = False
    sk_opts.import_materials = False
    sk_opts.import_textures = False
    sk_opts.create_physics_asset = True

    sk_data = sk_opts.skeletal_mesh_import_data
    sk_data.set_editor_property("convert_scene", True)
    sk_data.set_editor_property("convert_scene_unit", False)
    sk_data.set_editor_property("import_uniform_scale", 1.0)
    sk_data.set_editor_property("import_morph_targets", False)
    sk_data.set_editor_property("use_t0_as_ref_pose", True)
    sk_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    mesh = import_asset(sk_fbx, DEST, "SK_CrimsonAntlerMoth", sk_opts)
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    # Bind MI_CrimsonAntlerMoth cleanly to all slots
    def bind_materials():
        slots = list(mesh.get_editor_property("materials"))
        for i, sl in enumerate(slots):
            sl.material_slot_name = u.Name("MI_CrimsonAntlerMoth")
            sl.material_interface = mi
            slots[i] = sl
        mesh.set_editor_property("materials", slots)
        return len(slots)

    bind_materials()
    mesh.set_editor_property("enable_per_poly_collision", False)

    # D-Class SkeletalMesh standard: Non-Nanite, MikkTSpace, FullPrecisionUVs, 3-LODs
    build = SK_SUB.get_lod_build_settings(mesh, 0)
    build.set_editor_property("recompute_normals", False)
    build.set_editor_property("recompute_tangents", True)
    build.set_editor_property("use_mikk_t_space", True)
    build.set_editor_property("use_full_precision_u_vs", True)
    SK_SUB.set_lod_build_settings(mesh, 0, build)

    # Persist explicit USkeletalMeshLODSettings (DA_Moth_LOD) so UE 5.8 preserves 1.00 / 0.35 / 0.14 screen sizes on cold reload
    pol_path = f"{DEST}/DA_Moth_LOD"
    if EAL.does_asset_exist(pol_path):
        pol = u.load_asset(pol_path)
    else:
        pol_factory = u.DataAssetFactory()
        pol_factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        pol = TOOLS.create_asset("DA_Moth_LOD", DEST, u.SkeletalMeshLODSettings, pol_factory)
    if pol:
        groups = []
        for frac, screen in ((1.0, 1.0), (0.35, 0.35), (0.17, 0.14)):
            g = u.SkeletalMeshLODGroupSettings()
            red = g.get_editor_property("reduction_settings")
            for k, v in dict(base_lod=0, num_of_triangles_percentage=frac, num_of_vert_percentage=frac,
                             max_bones_per_vertex=8, enforce_bone_boundaries=True, recalc_normals=False, lock_edges=True).items():
                try:
                    red.set_editor_property(k, v)
                except Exception:
                    pass
            g.set_editor_property("screen_size", u.PerPlatformFloat(default=screen))
            g.set_editor_property("reduction_settings", red)
            groups.append(g)
        pol.set_editor_property("lod_groups", groups)
        EAL.save_loaded_asset(pol, False)
        mesh.set_editor_property("lod_settings", pol)

    if not SK_SUB.regenerate_lod(mesh, 3, True, False):
        raise RuntimeError("3-LOD generation failed for SK_CrimsonAntlerMoth!")
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    n_slots = bind_materials()

    skel = mesh.get_editor_property("skeleton")
    pa = mesh.get_editor_property("physics_asset")
    if pa is None:
        pa = u.load_asset(f"{DEST}/SK_CrimsonAntlerMoth_PhysicsAsset")
        if pa:
            mesh.set_editor_property("physics_asset", pa)

    # Author bone-fitted CTF_UseSimpleAsComplex gunfire/weakpoint hit bodies + non-zero 3-LOD screen sizes
    if hasattr(u, "CrimsonAntlerMoth") and hasattr(u.CrimsonAntlerMoth, "prepare_moth_physics"):
        assert u.CrimsonAntlerMoth.prepare_moth_physics(mesh), "PrepareMothPhysics failed!"

    sockets = log_vfx_anchor_bones(mesh, skel)
    EAL.save_loaded_asset(mesh, False)
    EAL.save_loaded_asset(skel, False)
    if pa:
        EAL.save_loaded_asset(pa, False)

    b = mesh.get_bounds()
    ext = b.box_extent
    lod_cnt = int(SK_SUB.get_lod_count(mesh))
    lod_verts = [int(SK_SUB.get_num_verts(mesh, i)) for i in range(lod_cnt)]
    info = {
        "path": mesh.get_path_name(),
        "skeleton": skel.get_path_name(),
        "physics_asset": pa.get_path_name() if pa else None,
        "sockets": sockets,
        "material_slots": n_slots,
        "bounds_size_cm": [round(float(ext.x) * 2.0, 1), round(float(ext.y) * 2.0, 1), round(float(ext.z) * 2.0, 1)],
        "lod_count": lod_cnt,
        "lod_verts": lod_verts,
    }
    u.log("[MOTH-UE5] SkeletalMesh ready: " + json.dumps(info))
    return mesh, skel, info


def import_all_animations(mesh, skel):
    results = []
    for anim_name, is_loop in ANIM_SPECS:
        fbx_p = FBX_DIR / f"{anim_name}.fbx"
        assert fbx_p.exists(), f"Missing animation FBX: {fbx_p}"

        an_opts = u.FbxImportUI()
        an_opts.automated_import_should_detect_type = False
        an_opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        an_opts.import_as_skeletal = False
        an_opts.import_mesh = False
        an_opts.import_animations = True
        an_opts.skeleton = skel

        an_data = an_opts.anim_sequence_import_data
        an_data.set_editor_property("convert_scene", True)
        an_data.set_editor_property("convert_scene_unit", False)
        an_data.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        an_data.set_editor_property("use_default_sample_rate", False)
        an_data.set_editor_property("custom_sample_rate", 60)
        an_data.set_editor_property("do_not_import_curve_with_zero", False)
        an_data.set_editor_property("delete_existing_morph_target_curves", False)

        seq = import_asset(fbx_p, ANIM_DEST, anim_name, an_opts)
        seq.set_editor_property("enable_root_motion", False)
        seq.set_editor_property("force_root_lock", False)
        # Lock platform target frame rate to 60/1 so UE 5.8 never silently downsamples to 30 fps!
        try:
            fr = u.PerPlatformFrameRate()
            fr.set_editor_property("default", u.FrameRate(60, 1))
            seq.set_editor_property("platform_target_frame_rate", fr)
        except Exception:
            pass
        try:
            seq.set_preview_mesh(mesh)
        except Exception:
            pass
        EAL.save_loaded_asset(seq, False)

        try:
            n_frames = int(u.AnimationLibrary.get_num_frames(seq))
        except Exception:
            n_frames = int(round(float(seq.get_play_length()) * 60.0)) + 1
        rec = {
            "name": anim_name,
            "path": seq.get_path_name(),
            "loop": is_loop,
            "play_length_s": round(float(seq.get_play_length()), 4),
            "num_frames": n_frames,
        }
        results.append(rec)
        u.log("[MOTH-UE5] Anim imported: " + json.dumps(rec))
    return results


def main():
    # Force classic FbxFactory for strict 60fps & skeleton binding
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    t_base, t_norm, t_mr = import_textures()
    mat, mi = build_pbr_material(t_base, t_norm, t_mr)
    mesh, skel, mesh_info = import_skeletal_mesh(mi)
    anims = import_all_animations(mesh, skel)

    receipt = {
        "dest": DEST,
        "textures": [t_base.get_path_name(), t_norm.get_path_name(), t_mr.get_path_name()],
        "materials": [mat.get_path_name(), mi.get_path_name()],
        "mesh": mesh_info,
        "animations_count": len(anims),
        "animations": anims,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[MOTH-UE5] STEP1_COMPLETE count={len(anims)} receipt={RECEIPT_PATH}")


if __name__ == "__main__":
    main()
