"""Step 8B: Unified UE 5.8 Headless Import & SM6+HWRT Zero-Error Shader Upgrade Script
for M16A2 Legendary Body "星陨仪轨 · 精密星图枪身系统" (M16AstralOrrery_20261215).

STRICT UE 5.8 SM6 + HWRT RULE ENFORCED THROUGHOUT:
  - ZERO `.Sample()` / `Texture2DSample()` / `ddx()` / `ddy()` inside ANY MaterialExpressionCustom!
  - 100% native MaterialExpressionTextureSampleParameter2D nodes feeding into pure-math Custom HLSL
    so BOTH SM6 Pixel Shaders AND Hardware Ray Tracing ClosestHit Shaders compile with 0 errors!

What this script creates / upgrades under /Game/Weapons/M16A2/AstralOrrery_20261215/:
  1. VFX/Textures/
       - T_M16Astral_PlasmaNoise_2K  (2K seamless linear mask, NeverStream=False, TA_WRAP)
       - T_M16Astral_BlastSigil_2K   (2K clamped linear mask, NeverStream=False, TA_CLAMP)
  2. VFX/Meshes/ (8 Non-Nanite, zero-collision StaticMeshes, each bound to its VFX Material)
       - SM_M16Astral_PlasmaBeam
       - SM_M16Astral_MuzzleCharge
       - SM_M16Astral_BlastCore
       - SM_M16Astral_BlastDome
       - SM_M16Astral_BlastRing
       - SM_M16Astral_BlastArcs
       - SM_M16Astral_BlastScorch
       - SM_M16Astral_CoreVentPlume
     AND Rings/SM_M16Astral_OrbCore (Non-Nanite, zero collision, bound to M_M16Astral_StarCore)
  3. VFX/Materials/ (8 SM6+HWRT Zero-Error Additive Unlit Blue Plasma Materials)
       - M_M16Astral_PlasmaBeam      (BeamAge, BeamLengthM, AdsDim)
       - M_M16Astral_MuzzleCharge    (ChargeAlpha, BurstAlpha, Flicker, AdsDim)
       - M_M16Astral_BlastCore       (BlastAge, Intensity; TwoSided=False)
       - M_M16Astral_BlastDome       (BlastAge, Intensity; Fresnel cellular shell)
       - M_M16Astral_BlastRing       (BlastAge, Intensity)
       - M_M16Astral_BlastArcs       (BlastAge, Intensity)
       - M_M16Astral_BlastScorch     (BlastAge, Intensity)
       - M_M16Astral_CoreVentPlume   (VentAlpha, CoreSpent)
  4. Materials/ (4 Upgraded Existing Weapon Materials, 100% idle-compatible with V4!)
       - M_M16Astral_StarCore        (+ChargeAlpha, ChargeFlicker, CoreSpent, AdsDim; Skel + Static usage!)
       - M_M16Astral_Waveguide       (+ChargeAlpha, ChargeFlicker, CoreSpent, AdsDim; Skel + Static usage!)
       - M_M16Astral_SpinTrail       (+ChargeAlpha, ChargeFlicker, CoreSpent, AdsDim)
       - M_M16Astral_SteelMaster     (+BarrelChargeGlow=0.0, ChargeFlicker=0.0; native TextureSampleParameter2D only!)
  5. Audio/ (16 SoundWaves: 8x 1P Stereo + 8x 3P Spatial Mono _3D + ATT_M16Astral_Plasma_3D radius 3200cm + CON_M16Astral_Plasma)
  6. Animations/A_M16_Astral_CoreSwap (imported at 120Hz + BC_M4Viewmodel if FBX exists)
  7. Receipt: F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/vfx_audio_anim_import_receipt.json
"""
from __future__ import annotations

import hashlib
import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

import unreal as u

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
SAVE = u.EditorLoadingAndSavingUtils

AO_GAME = "/Game/Weapons/M16A2/AstralOrrery_20261215"
VFX_GAME = f"{AO_GAME}/VFX"
VFX_MESH_GAME = f"{AO_GAME}/VFX/Meshes"
VFX_TEX_GAME = f"{AO_GAME}/VFX/Textures"
VFX_MAT_GAME = f"{AO_GAME}/VFX/Materials"
AUDIO_GAME = f"{AO_GAME}/Audio"
ANIM_GAME = f"{AO_GAME}/Animations"
RINGS_GAME = f"{AO_GAME}/Rings"
MAT_GAME = f"{AO_GAME}/Materials"
TEX_GAME = f"{AO_GAME}/Textures"

M16_SKEL_PATH = "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny_Skeleton"
BC_M4_VIEWMODEL_PATH = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16AstralOrrery_20261215")
VFX_MESH_SRC = SRC_ROOT / "VFX" / "Meshes"
VFX_TEX_SRC = SRC_ROOT / "VFX" / "Textures"
AUDIO_SRC = SRC_ROOT / "Audio" / "Masters"

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
ORB_CORE_FBX = PROD_DIR / "Exports" / "AnimRings" / "SM_M16Astral_OrbCore.fbx"
CORE_SWAP_ANIM_FBX = PROD_DIR / "Exports" / "A_M16_Astral_CoreSwap.fbx"

REV_TAG = "M16AstralOrrery_PlasmaVFX_Audio_20261215_v2"


# ─────────────────────────────────────────────────────────────────────────────
# Common Safe UE 5.8 Helpers
# ─────────────────────────────────────────────────────────────────────────────
def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def persist(obj):
    obj.modify()
    pkg = obj.get_outermost()
    if not (SAVE.save_packages([pkg], False) or E.save_loaded_asset(obj, False)):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj


def wire(src, sout: str, dst, din: str):
    if not L.connect_material_expressions(src, sout, dst, din):
        raise RuntimeError(f"Wire failed: {src.get_name()}.{sout} -> {dst.get_name()}.{din}")


def wire_any(src, sout: str, dst, candidates):
    for nm in candidates:
        if L.connect_material_expressions(src, sout, dst, nm):
            return
    raise RuntimeError(f"Wire failed: {src.get_name()}.{sout} -> {dst.get_name()}.{candidates}")


def set_mat_usage(mat: u.Material, usage, value: bool = True):
    if hasattr(L, "set_base_material_usage"):
        try:
            L.set_base_material_usage(mat, usage, bool(value))
            return
        except TypeError:
            try:
                L.set_base_material_usage(mat, usage)
                return
            except Exception:
                pass
    if hasattr(L, "set_material_usage"):
        try:
            L.set_material_usage(mat, usage, bool(value))
            return
        except TypeError:
            L.set_material_usage(mat, usage)


def get_or_create_mat(dest: str, name: str) -> u.Material:
    E.make_directory(dest)
    pkg = f"{dest}/{name}"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        L.delete_all_material_expressions(mat)
    else:
        mat = A.create_asset(name, dest, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed creating Material {pkg}")
    return mat


def make_scalar(mat, name: str, default: float, x: int, y: int):
    node = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    node.set_editor_property("parameter_name", name)
    node.set_editor_property("default_value", float(default))
    return node


def make_eye_inv(mat, x: int, y: int, lo: float = 0.42, hi: float = 1.60):
    eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, x - 180, y)
    clp = L.create_material_expression(mat, u.MaterialExpressionClamp, x, y)
    clp.set_editor_property("min_default", float(lo))
    clp.set_editor_property("max_default", float(hi))
    wire(eye, "", clp, "")
    return clp


def make_tex_sample_p(
    mat,
    param_name: str,
    tex_asset,
    uv_node,
    uv_pin: str,
    x: int,
    y: int,
    sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
):
    """Native MaterialExpressionTextureSampleParameter2D -> 100% SM6 + HWRT ClosestHit safe!"""
    node = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, x, y)
    node.set_editor_property("parameter_name", param_name)
    node.set_editor_property("texture", tex_asset)
    node.set_editor_property("sampler_type", sampler_type)
    if uv_node is not None:
        wire(uv_node, uv_pin, node, "UVs")
    return node


def make_custom(
    mat,
    desc: str,
    code: str,
    inputs: list[tuple[str, object, str]],
    output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
    extra_outputs: list[tuple[str, object]] | None = None,
    x: int = -300,
    y: int = 0,
):
    # Static self-guard: NEVER allow .Sample / Texture2DSample / ddx / ddy inside Custom HLSL!
    for forbidden in ("Texture2DSample", ".Sample(", ".SampleLevel(", "ddx(", "ddy("):
        if forbidden in code:
            raise RuntimeError(f"HWRT/SM6 VIOLATION: forbidden token '{forbidden}' inside Custom node '{desc}'!")
    c = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    c.set_editor_property("output_type", output_type)
    c.set_editor_property("description", desc)
    c.set_editor_property("code", code)
    c_in = []
    for nm, _, _ in inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    c.set_editor_property("inputs", c_in)
    if extra_outputs:
        c_out = []
        for onm, otype in extra_outputs:
            co = u.CustomOutput()
            co.set_editor_property("output_name", onm)
            co.set_editor_property("output_type", otype)
            c_out.append(co)
        c.set_editor_property("additional_outputs", c_out)
    for nm, node, pin in inputs:
        wire(node, pin, c, nm)
    return c


def configure_vfx_additive_unlit(mat: u.Material, two_sided: bool = True, niagara_sprites: bool = False):
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", bool(two_sided))
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("cast_ray_traced_shadows", False)
    set_mat_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH, True)
    if niagara_sprites:
        set_mat_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)


def configure_vfx_translucent(
    mat: u.Material,
    lit: bool = False,
    two_sided: bool = True,
    volumetric_lighting: bool = False,
    niagara_sprites: bool = False,
    refraction: bool = False,
):
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property(
        "shading_model",
        u.MaterialShadingModel.MSM_DEFAULT_LIT if lit else u.MaterialShadingModel.MSM_UNLIT,
    )
    mat.set_editor_property("two_sided", bool(two_sided))
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("cast_ray_traced_shadows", False)
    for prop_name, prop_val in (
        ("disable_depth_test", False),
        ("output_translucent_velocity", False),
        ("is_translucency_velocity_from_depth", False),
        ("allow_front_layer_translucency", False),
    ):
        try:
            mat.set_editor_property(prop_name, prop_val)
        except Exception:
            pass
    if lit:
        try:
            mode = (
                u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL
                if volumetric_lighting
                else u.TranslucencyLightingMode.TLM_VOLUMETRIC_DIRECTIONAL
            )
            mat.set_editor_property("translucency_lighting_mode", mode)
        except Exception:
            pass
    try:
        mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    except Exception:
        pass
    if refraction:
        for enum_cls_name in ("RefractionMode", "EMaterialRefractionMode"):
            enum_cls = getattr(u, enum_cls_name, None)
            if enum_cls is not None and hasattr(enum_cls, "RM_INDEX_OF_REFRACTION"):
                try:
                    mat.set_editor_property("refraction_method", enum_cls.RM_INDEX_OF_REFRACTION)
                    break
                except Exception:
                    pass
    set_mat_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH, True)
    if niagara_sprites:
        set_mat_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)


def make_const(mat, val: float, x: int, y: int):
    c = L.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
    c.set_editor_property("r", float(val))
    return c


def make_depth_fade(mat, opacity_node, opacity_pin: str, fade_cm: float, x: int, y: int):
    df = L.create_material_expression(mat, u.MaterialExpressionDepthFade, x, y)
    df.set_editor_property("fade_distance_default", float(fade_cm))
    in_names = [str(n) for n in L.get_material_expression_input_names(df)]
    wire(opacity_node, opacity_pin, df, in_names[0] if in_names else "Opacity")
    return df


def compile_and_check_mat(mat: u.Material):
    errs = L.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Material compile errors on {mat.get_path_name()}: {errs}")


def make_view_ts(mat, x: int, y: int):
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, x - 200, y)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, x, y)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    return cam_ts


# ─────────────────────────────────────────────────────────────────────────────
# 1. Import 2K Procedural VFX Textures (NeverStream=False, srgb=False, TC_DEFAULT)
# ─────────────────────────────────────────────────────────────────────────────
def import_vfx_texture(src: Path, name: str, clamped: bool) -> u.Texture2D:
    if not src.exists():
        raise FileNotFoundError(f"Missing VFX texture: {src}")
    E.make_directory(VFX_TEX_GAME)
    pkg = f"{VFX_TEX_GAME}/{name}"
    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = VFX_TEX_GAME
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    A.import_asset_tasks([task])

    tx = u.load_asset(pkg)
    if not isinstance(tx, u.Texture2D):
        raise RuntimeError(f"Failed importing Texture2D {pkg}")
    tx.set_editor_property("never_stream", False)
    tx.set_editor_property("virtual_texture_streaming", False)
    tx.set_editor_property("srgb", False)
    tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_EFFECTS)
    tx.set_editor_property("max_texture_size", 2048)
    if clamped:
        tx.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    else:
        tx.set_editor_property("address_x", u.TextureAddress.TA_WRAP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_WRAP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    E.set_metadata_tag(tx, "M16AstralVfxTexSHA", sha256_of(src))
    persist(tx)
    u.log(f"IMPORTED_VFX_TEX: {pkg} (2K, clamped={clamped})")
    return tx


# ─────────────────────────────────────────────────────────────────────────────
# 2. Import StaticMeshes (8 VFX Meshes + SM_M16Astral_OrbCore, Non-Nanite, NoCollision)
# ─────────────────────────────────────────────────────────────────────────────
def import_clean_static_mesh(src: Path, dest_dir: str, name: str) -> u.StaticMesh:
    if not src.exists():
        raise FileNotFoundError(f"Missing StaticMesh FBX: {src}")
    E.make_directory(dest_dir)
    pkg = f"{dest_dir}/{name}"

    flag = "Interchange.FeatureFlags.Import.FBX"
    prev_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_materials = False
        opts.import_textures = False
        opts.import_animations = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

        sm_opts = opts.static_mesh_import_data
        sm_opts.combine_meshes = True
        sm_opts.auto_generate_collision = False
        sm_opts.generate_lightmap_u_vs = False
        sm_opts.build_nanite = False
        sm_opts.remove_degenerates = False
        sm_opts.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sm_opts.vertex_color_import_option = u.VertexColorImportOption.REPLACE
        sm_opts.import_uniform_scale = 1.0

        task = u.AssetImportTask()
        task.filename = str(src)
        task.destination_path = dest_dir
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.options = opts
        task.factory = u.FbxFactory()
        A.import_asset_tasks([task])
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")

    sm = u.load_asset(pkg)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing StaticMesh {pkg}")

    # Strictly Non-Nanite & Zero Collision
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    if sm_sub:
        try:
            sm_sub.remove_collisions(sm)
        except Exception as ex:
            u.log_warning(f"remove_collisions note on {name}: {ex}")
    try:
        bs = sm.get_editor_property("body_setup")
        if bs:
            agg = bs.get_editor_property("agg_geom")
            if agg:
                for field in ("sphere_elems", "box_elems", "sphyl_elems", "convex_elems"):
                    try:
                        agg.set_editor_property(field, [])
                    except Exception:
                        pass
    except Exception:
        pass
    sm.set_editor_property("allow_cpu_access", False)
    persist(sm)
    bb = sm.get_bounding_box()
    ext = (round(0.5*(bb.max.x-bb.min.x), 2), round(0.5*(bb.max.y-bb.min.y), 2), round(0.5*(bb.max.z-bb.min.z), 2))
    u.log(f"IMPORTED_CLEAN_SM: {pkg} extent_cm={ext}")
    return sm


# ─────────────────────────────────────────────────────────────────────────────
# 3. Author ALL 8 SM6 + HWRT Zero-Error Blue Plasma VFX Materials
#    (100% Native TextureSampleParameter2D -> Pure-Math Custom HLSL!)
# ─────────────────────────────────────────────────────────────────────────────
def build_vfx_plasma_beam_mat(tex_noise) -> u.Material:
    """M_M16Astral_PlasmaBeam V2 (Translucent, Unlit, TwoSided=True, DepthFade=10cm)
    High-contrast daylight+night rail beam: dark ionized indigo vapor sheath framing a razor white-blue filament core!
    Params: BeamAge (0..1), BeamLengthM (default 12.0), AdsDim (default 1.0)."""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_PlasmaBeam")
    configure_vfx_translucent(mat, lit=False, two_sided=True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1360, -160)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -1360, -60)
    p_age = make_scalar(mat, "BeamAge", 0.0, -1360, 40)
    p_len = make_scalar(mat, "BeamLengthM", 12.0, -1360, 120)
    p_ads = make_scalar(mat, "AdsDim", 1.0, -1360, 200)
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -940, 320)
    eye = make_eye_inv(mat, -760, 440)

    uv_code = """
    float lenTile = clamp(BeamLengthM * 0.48, 1.0, 26.0);
    UVB = float2(UV0.x * lenTile * 1.85 - Time * 5.2 - BeamAge * 2.4, UV0.y * 2.4 + Time * 1.5);
    return float2(UV0.x * lenTile - Time * 7.4 - BeamAge * 3.2, UV0.y * 1.6 - Time * 0.9);
    """
    uv_calc = make_custom(
        mat, "PlasmaBeam_UV_V2", uv_code,
        [("UV0", uv0, ""), ("Time", t_node, ""), ("BeamAge", p_age, ""), ("BeamLengthM", p_len, "")],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT2,
        extra_outputs=[("UVB", u.CustomMaterialOutputType.CMOT_FLOAT2)],
        x=-1040, y=-80,
    )
    n_a = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "", -760, -160)
    n_b = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "UVB", -760, 40)

    shade_code = """
    float age = saturate(BeamAge);
    float ads = clamp(AdsDim, 0.25, 1.0);
    // VtxRGB.g: 1.0=Razor Filament Core, 0.55=Crackling Helix Arcs, 0.15=Dark Ionized Vapor Sheath
    float isCore  = smoothstep(0.75, 0.95, VtxRGB.g);
    float isHelix = smoothstep(0.32, 0.52, VtxRGB.g) * (1.0 - isCore);
    float isCard  = 1.0 - smoothstep(0.25, 0.45, VtxRGB.g);

    float endSoft = smoothstep(0.00, 0.035, UV0.x) * (1.0 - smoothstep(0.96, 1.00, UV0.x));
    float widthSoft = pow(saturate(1.0 - abs(UV0.y * 2.0 - 1.0)), lerp(2.0, 1.35, isHelix));
    float layerShape = lerp(widthSoft * saturate(VtxA), 1.0, isCore);

    float web   = saturate(NA.r * 0.68 + NB.r * 0.52);
    float neb   = saturate(NA.g * 0.60 + NB.g * 0.48);
    float spark = pow(saturate(NA.b + NB.b * 0.8), 1.5);

    float lifeCore  = pow(saturate(1.0 - age * 1.45), 1.25);
    float lifeHelix = pow(saturate(1.0 - age * 1.25), 1.45) * smoothstep(age * 0.90 - 0.14, age * 0.90 + 0.08, web * 0.72 + neb * 0.28);
    float lifeVapor = (1.0 - smoothstep(0.25, 1.00, age)) * smoothstep(age * 0.85 - 0.12, age * 0.85 + 0.18, neb);

    float3 darkVapor    = float3(0.012, 0.024, 0.065);
    float3 deepCobalt   = float3(0.02,  0.22,  0.98);
    float3 electricCyan = float3(0.10,  0.72,  1.00);
    float3 starWhite    = float3(0.92,  0.99,  1.00);

    float coreMask  = isCore * lifeCore;
    float helixMask = isHelix * pow(saturate(web * 1.15 + spark * 0.65), 1.35) * layerShape * lifeHelix;
    float vaporMask = isCard * (0.35 + 0.85 * neb) * pow(layerShape, 1.25) * lifeVapor;

    // Dark ionized smoke trail provides crisp silhouette in bright daylight while core/helices blaze!
    float3 col = darkVapor * vaporMask * 1.25;
    col += lerp(deepCobalt, electricCyan, saturate(web * 0.75 + 0.25)) * (helixMask * 3.2 + vaporMask * pow(web, 2.2) * 1.45) * EyeInv;
    col += lerp(electricCyan, starWhite, saturate(0.75 + 0.25 * web)) * (coreMask * 4.6 + helixMask * pow(web, 2.2) * 2.2) * EyeInv;

    OpacOut = saturate((coreMask * 0.96 + helixMask * 0.90 + vaporMask * 0.52) * endSoft * ads);
    return col * endSoft * ads;
    """
    sh = make_custom(
        mat, "PlasmaBeam_Shade_V2", shade_code,
        [
            ("UV0", uv0, ""), ("Time", t_node, ""), ("BeamAge", p_age, ""), ("AdsDim", p_ads, ""),
            ("VtxRGB", vcol, ""), ("VtxA", vcol, "A"),
            ("NA", n_a, "RGB"), ("NB", n_b, "RGB"), ("EyeInv", eye, ""),
        ],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        extra_outputs=[("OpacOut", u.CustomMaterialOutputType.CMOT_FLOAT1)],
        x=-340, y=40,
    )
    df = make_depth_fade(mat, sh, "OpacOut", 10.0, -40, 220)
    L.connect_material_property(sh, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    compile_and_check_mat(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_VFX_MAT_V2: M_M16Astral_PlasmaBeam (Translucent dark-vapor + razor core)")
    return mat


def build_vfx_muzzle_charge_mat(tex_noise) -> u.Material:
    """M_M16Astral_MuzzleCharge (Additive, Unlit, TwoSided=True)
    Params: ChargeAlpha (0..1), BurstAlpha (0..1), Flicker (0..1), AdsDim (default 1.0)."""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_MuzzleCharge")
    configure_vfx_additive_unlit(mat, two_sided=True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1380, -180)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -1380, -80)
    p_chg = make_scalar(mat, "ChargeAlpha", 0.0, -1380, 0)
    p_bst = make_scalar(mat, "BurstAlpha", 0.0, -1380, 80)
    p_flk = make_scalar(mat, "Flicker", 0.0, -1380, 160)
    p_ads = make_scalar(mat, "AdsDim", 1.0, -1380, 240)
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -940, 340)
    eye = make_eye_inv(mat, -760, 460)

    uv_code = """
    float spd = 1.6 + saturate(ChargeAlpha) * 4.8 + saturate(BurstAlpha) * 6.0;
    UVB = float2(UV0.x * 2.8 - Time * (spd * 1.35), UV0.y * 2.4 + Time * 0.9);
    return float2(UV0.x * 1.8 - Time * spd, UV0.y * 1.6 - Time * 0.55);
    """
    uv_calc = make_custom(
        mat, "MuzzleCharge_UV", uv_code,
        [("UV0", uv0, ""), ("Time", t_node, ""), ("ChargeAlpha", p_chg, ""), ("BurstAlpha", p_bst, "")],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT2,
        extra_outputs=[("UVB", u.CustomMaterialOutputType.CMOT_FLOAT2)],
        x=-1040, y=-80,
    )
    n_a = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "", -760, -160)
    n_b = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "UVB", -760, 40)

    shade_code = """
    float chg = saturate(ChargeAlpha);
    float bst = saturate(BurstAlpha);
    float flk = saturate(Flicker);
    float ads = clamp(AdsDim, 0.22, 1.0);
    float active = max(chg, bst);
    if (active < 0.001) return float3(0.0, 0.0, 0.0);

    // Sub-assemblies encoded in VtxRGB.g:
    //   0.25 = Barrel Axial Convergence Petals
    //   0.65 = Forward Ionization Halo Cone + Twin Focus Rings
    //   1.00 = Muzzle Singularity Star-Flash Cross Quads
    float isStar  = smoothstep(0.82, 0.96, VtxRGB.g);
    float isHalo  = smoothstep(0.45, 0.62, VtxRGB.g) * (1.0 - isStar);
    float isPetal = 1.0 - smoothstep(0.35, 0.52, VtxRGB.g);

    float web   = saturate(NA.r * 0.65 + NB.r * 0.55);
    float neb   = saturate(NA.g * 0.62 + NB.g * 0.45);
    float spark = pow(saturate(NA.b + NB.b * 0.7), 1.35);

    // 1) Barrel petals stream plasma energy forward along the 31mm square barrel toward the crown!
    float surgeWave = 0.55 + 0.45 * sin(UV0.x * 14.0 - Time * (8.0 + chg * 18.0));
    float petalEnergy = isPetal * pow(saturate(VtxA), 1.35) * (0.35 + 1.15 * web + 0.55 * neb) * surgeWave * (chg * 1.15 + bst * 0.75);

    // 2) Forward ionization cone + gyro focusing rings intensify dramatically as charge approaches 1.0!
    float haloEnergy = isHalo * saturate(VtxA) * (0.40 + 1.25 * web + 0.85 * spark) * (pow(chg, 0.85) * 1.35 + bst * 1.85);

    // 3) Star-flash cross quads: tight focused sapphire glint during charge -> blinding plasma star flare on BurstAlpha!
    float2 q = (UV0 - float2(0.5, 0.5)) * 2.0;
    float qr = length(q);
    float qKill = pow(1.0 - smoothstep(0.35, 0.90, qr), 1.6);
    float starCore = exp(-pow(qr / lerp(0.16, 0.34, bst), 2.0));
    float starRays = (exp(-abs(q.x) * 14.0) * exp(-pow(abs(q.y) / 0.58, 2.0))
                    + exp(-abs(q.y) * 14.0) * exp(-pow(abs(q.x) / 0.58, 2.0))) * 0.85;
    float starEnergy = isStar * qKill * (starCore * (0.55 * pow(chg, 1.4) + 2.40 * bst) + starRays * (0.28 * pow(chg, 1.2) + 1.95 * bst) * (0.78 + 0.44 * neb));

    float strobe = 1.0 + flk * (0.55 + 0.55 * sin(Time * 68.0 + web * 8.0));

    float3 deepCobalt   = float3(0.015, 0.18, 0.95);
    float3 electricCyan = float3(0.08,  0.68, 1.00);
    float3 starWhite    = float3(0.86,  0.98, 1.00);

    float totalE = (petalEnergy + haloEnergy + starEnergy) * strobe;
    float hotMask = saturate(starEnergy * 0.65 + pow(web, 2.2) * (chg * 0.55 + bst * 0.9) + spark * 0.85);

    float3 col = lerp(deepCobalt, electricCyan, saturate(totalE * 0.72 + web * 0.35));
    col = lerp(col, starWhite, saturate(hotMask));
    return col * totalE * ads * 2.45 * EyeInv;
    """
    sh = make_custom(
        mat, "MuzzleCharge_Shade", shade_code,
        [
            ("UV0", uv0, ""), ("Time", t_node, ""),
            ("ChargeAlpha", p_chg, ""), ("BurstAlpha", p_bst, ""), ("Flicker", p_flk, ""), ("AdsDim", p_ads, ""),
            ("VtxRGB", vcol, ""), ("VtxA", vcol, "A"),
            ("NA", n_a, "RGB"), ("NB", n_b, "RGB"), ("EyeInv", eye, ""),
        ],
        x=-340, y=40,
    )
    L.connect_material_property(sh, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_VFX_MAT: M_M16Astral_MuzzleCharge")
    return mat


def build_vfx_blast_core_mat(tex_noise, tex_pyro) -> u.Material:
    """M_M16Astral_BlastCore V2 (Translucent, Unlit, TwoSided=False, DepthFade=12cm)
    Phase 0 (BlastAge 0.00..0.11): Pitch-black gravitic singularity implosion void with razor ice-blue horizon!
    Phase 1 (BlastAge 0.11..1.00): Jagged displaced inner plasma fireball cracking dark indigo crust to white-cyan fire!
    Params: BlastAge (0..1), Intensity (default 1.0)."""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_BlastCore")
    configure_vfx_translucent(mat, lit=False, two_sided=False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1380, -180)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -1380, -80)
    p_age = make_scalar(mat, "BlastAge", 0.0, -1380, 0)
    p_int = make_scalar(mat, "Intensity", 1.0, -1380, 80)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -940, 220)
    cam = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -940, 300)
    nrm = L.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -940, 380)
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -940, 460)
    eye = make_eye_inv(mat, -760, 560)

    uv_code = """
    UVB = float2(UV0.x * 2.6 - Time * 1.1 - BlastAge * 1.5, UV0.y * 2.2 + Time * 0.9);
    return float2(UV0.x * 1.8 + Time * 1.4 + BlastAge * 1.8, UV0.y * 1.8 - Time * 0.8);
    """
    uv_calc = make_custom(
        mat, "BlastCore_UV_V2", uv_code,
        [("UV0", uv0, ""), ("Time", t_node, ""), ("BlastAge", p_age, "")],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT2,
        extra_outputs=[("UVB", u.CustomMaterialOutputType.CMOT_FLOAT2)],
        x=-1060, y=-80,
    )
    n_a = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "", -760, -160)
    p_a = make_tex_sample_p(mat, "TexPyro", tex_pyro, uv_calc, "UVB", -760, 40)

    shade_code = """
    float age = saturate(BlastAge);
    float3 vWS = normalize(Cam - P);
    float3 nWS = normalize(NrmWS);
    float ndv = saturate(abs(dot(nWS, vWS)));
    float fres = pow(1.0 - ndv, 3.2);

    // VtxRGB.g: 0.0 = Inner Dark Singularity Shell, 1.0 = Displaced Jagged Plasma Fireball Lobes
    // VtxRGB.r: Baked crevice depth (1.0 deep hot rift, 0.0 cool dark protruding crust!)
    float isLobes = smoothstep(0.35, 0.70, VtxRGB.g);
    float crevice = saturate(VtxRGB.r);
    float web = saturate(NA.r);
    float pyroDens = saturate(PA.r);
    float pyroHeat = saturate(PA.g);

    // Phase 0 (0.00..0.115): Dark abyssal singularity collapse pulling light inward!
    float isImplode = 1.0 - smoothstep(0.095, 0.125, age);
    float impShellMask = (1.0 - isLobes) * isImplode;
    float3 impCol = lerp(float3(0.002, 0.004, 0.014), float3(0.32, 0.88, 1.00) * 3.8 * EyeInv, pow(fres, 1.25) * (0.75 + 0.55 * web));
    float impOpac = impShellMask * saturate(0.95 * pow(ndv, 0.25) + fres * 0.90);

    // Phase 1 (0.105..1.00): Violently displaced inner plasma fireball cracking dark charred crust!
    float bAge = saturate((age - 0.105) / 0.895);
    float crackMask = saturate(pow(crevice, 1.85) * 0.75 + pow(pyroHeat, 1.4) * 0.50 + pow(web, 2.2) * 0.45);
    float coolCurve = exp(-pow(bAge / 0.32, 1.45));
    float burnErode = smoothstep(bAge * 1.18 - 0.14, bAge * 1.18 + 0.12, pyroDens * 0.65 + crevice * 0.35);

    float3 darkCrust   = float3(0.012, 0.018, 0.038);
    float3 deepSapph   = float3(0.02,  0.22,  0.96);
    float3 electricCy  = float3(0.12,  0.76,  1.00);
    float3 whiteHot    = float3(0.94,  0.99,  1.00);

    float heat = saturate(crackMask * (0.18 + 1.35 * coolCurve));
    float3 fireCol = lerp(darkCrust, deepSapph, smoothstep(0.24, 0.54, heat));
    fireCol = lerp(fireCol, electricCy * 2.2 * EyeInv, smoothstep(0.48, 0.78, heat));
    fireCol = lerp(fireCol, whiteHot * 3.8 * EyeInv, smoothstep(0.74, 0.96, heat) * (0.35 + 0.65 * exp(-bAge * 3.8)));

    float burstMask = isLobes * (1.0 - isImplode) * burnErode * (1.0 - smoothstep(0.72, 1.00, bAge));
    float burstOpac = burstMask * saturate(0.88 * (0.55 + 0.45 * pyroDens));

    OpacOut = saturate(impOpac + burstOpac);
    return (impCol * impShellMask + fireCol * burstMask) * max(Intensity, 0.0);
    """
    sh = make_custom(
        mat, "BlastCore_Shade_V2", shade_code,
        [
            ("P", wpos, ""), ("Cam", cam, ""), ("NrmWS", nrm, ""),
            ("BlastAge", p_age, ""), ("Intensity", p_int, ""), ("VtxRGB", vcol, ""),
            ("NA", n_a, "RGB"), ("PA", p_a, "RGB"), ("EyeInv", eye, ""),
        ],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        extra_outputs=[("OpacOut", u.CustomMaterialOutputType.CMOT_FLOAT1)],
        x=-340, y=60,
    )
    df = make_depth_fade(mat, sh, "OpacOut", 12.0, -40, 240)
    L.connect_material_property(sh, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    compile_and_check_mat(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_VFX_MAT_V2: M_M16Astral_BlastCore (Dark Singularity Implosion -> Displaced Fireball)")
    return mat


def build_vfx_blast_dome_mat(tex_noise, tex_pyro) -> u.Material:
    """M_M16Astral_BlastDome V2 (Translucent, DefaultLit Volumetric, TwoSided=False, DepthFade=24cm)
    TRUE 3A VOLUMETRIC PYROCLASTIC PLASMA SMOKE:
      - Dark charred obsidian-indigo billowing cloud exterior (lit by real daylight sun/sky -> huge contrast on white marble!)
      - Blazing electric-sapphire-to-white blackbody plasma trapped INSIDE sculpted deep valleys (VtxRGB.r * Pyro.g)
      - Cools organically from ionized plasma cloud -> rolling dark soot -> turbulent convective erosion!
    Params: BlastAge (0..1), Intensity (default 1.0)."""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_BlastDome")
    configure_vfx_translucent(mat, lit=True, two_sided=False, volumetric_lighting=True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1380, -180)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -1380, -80)
    p_age = make_scalar(mat, "BlastAge", 0.0, -1380, 0)
    p_int = make_scalar(mat, "Intensity", 1.0, -1380, 80)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -940, 220)
    cam = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -940, 300)
    nrm = L.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -940, 380)
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -940, 460)
    eye = make_eye_inv(mat, -760, 560)

    uv_code = """
    // Slow rolling convective turbulence across sculpted cloud lobes
    UVB = float2(UV0.x * 2.2 - Time * 0.16 - BlastAge * 0.32, UV0.y * 2.2 - Time * 0.24 - BlastAge * 0.45);
    return float2(UV0.x * 1.5 + Time * 0.12, UV0.y * 1.5 - Time * 0.30 - BlastAge * 0.55);
    """
    uv_calc = make_custom(
        mat, "BlastSmoke_UV_V2", uv_code,
        [("UV0", uv0, ""), ("Time", t_node, ""), ("BlastAge", p_age, "")],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT2,
        extra_outputs=[("UVB", u.CustomMaterialOutputType.CMOT_FLOAT2)],
        x=-1060, y=-80,
    )
    p_a = make_tex_sample_p(mat, "TexPyro", tex_pyro, uv_calc, "", -760, -160)
    n_b = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "UVB", -760, 40)

    shade_code = """
    float age = saturate(BlastAge);
    float3 vWS = normalize(Cam - P);
    float3 nWS = normalize(NrmWS);
    float ndv = saturate(abs(dot(nWS, vWS)));

    // Baked vertex attributes from sculpted multi-lobe cauliflower mesh:
    //   VtxRGB.r = Crevice/cavity depth (1.0 deep inner fissure -> 0.0 outer protruding cool smoke lobe!)
    //   VtxRGB.b = Height/radial gradient (0.0 base -> 1.0 upper rising crown)
    float crevice = saturate(VtxRGB.r);
    float cloudDens = saturate(PA.r * 0.72 + NB.g * 0.38);
    float pyroHeat  = saturate(PA.g * 0.75 + NB.r * 0.35);
    float embers    = pow(saturate(PA.b + NB.b * 0.65), 1.8);

    // Directional sky/ground faux-hemisphere shading baked gently into dark obsidian charcoal smoke
    // so cloud lobes have rich 3D volume even under unshadowed translucent lighting!
    float upLight = 0.5 + 0.5 * nWS.z;
    float3 sootDark = float3(0.016, 0.022, 0.038);
    float3 sootMid  = float3(0.052, 0.066, 0.095);
    float3 sootRim  = float3(0.110, 0.145, 0.210);
    float3 baseCol  = lerp(sootDark, sootMid, saturate(upLight * 0.65 + (1.0 - crevice) * 0.35));
    baseCol = lerp(baseCol, sootRim, pow(1.0 - ndv, 2.6) * 0.35);
    // Slightly lighter slate soot as smoke cools & expands late in life
    baseCol = lerp(baseCol, baseCol * 1.35 + float3(0.015, 0.018, 0.024), smoothstep(0.35, 0.90, age));

    // Internal blackbody sapphire plasma fire STRICTLY locked inside deep sculpted crevices!
    // Outer 75% of billowing cauliflower lobes stay rich DARK OBSIDIAN CHARCOAL SMOKE (huge daylight contrast!),
    // while deep inner rifts blaze white-cyan early (0.00..0.28), cool to cobalt veins (0.28..0.55), then pure dark soot (>0.58)!
    float coreCool = exp(-pow(age / 0.27, 1.55));
    float deepRift = pow(crevice, 2.35) * pow(saturate(pyroHeat * 1.15), 1.65);
    float fineCrack = pow(NB.r, 3.2) * pow(crevice, 1.8) * 0.55;
    float heat = saturate((deepRift * 1.45 + fineCrack) * coreCool * 1.65);

    float3 deepIndigo   = float3(0.015, 0.14, 0.82);
    float3 electricBlue = float3(0.08,  0.64, 1.00);
    float3 plasmaWhite  = float3(0.92,  0.99, 1.00);

    float3 em = float3(0.0, 0.0, 0.0);
    em += deepIndigo   * smoothstep(0.24, 0.56, heat) * 1.40;
    em += electricBlue * smoothstep(0.48, 0.78, heat) * 2.90;
    em += plasmaWhite  * smoothstep(0.74, 0.96, heat) * 4.20 * (0.30 + 0.70 * exp(-age * 4.5));
    // Sparse cooling sapphire embers strictly along deep fissures early
    em += electricBlue * embers * pow(crevice, 1.6) * pow(saturate(1.0 - age * 1.45), 1.8) * 1.65;

    // Convective billowing opacity + smooth turbulent erosion dissolve (outer cool tips erode late)
    float diss = smoothstep(0.28, 0.98, age);
    float erodeField = cloudDens * 0.72 + crevice * 0.28;
    float alive = smoothstep(diss - 0.14, diss + 0.14, erodeField);
    float softSilhouette = smoothstep(0.03, 0.34, ndv);
    float lifeFade = smoothstep(0.00, 0.04, age) * (1.0 - smoothstep(0.82, 1.00, age));

    EmissiveOut = em * alive * lifeFade * max(Intensity, 0.0) * EyeInv;
    OpacOut = saturate(alive * softSilhouette * lifeFade * lerp(0.94, 0.52, age) * (0.76 + 0.38 * cloudDens));
    return baseCol;
    """
    sh = make_custom(
        mat, "BlastSmoke_Shade_V2", shade_code,
        [
            ("P", wpos, ""), ("Cam", cam, ""), ("NrmWS", nrm, ""),
            ("BlastAge", p_age, ""), ("Intensity", p_int, ""), ("VtxRGB", vcol, ""),
            ("PA", p_a, "RGB"), ("NB", n_b, "RGB"), ("EyeInv", eye, ""),
        ],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        extra_outputs=[
            ("EmissiveOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OpacOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
        x=-340, y=60,
    )
    df = make_depth_fade(mat, sh, "OpacOut", 24.0, -40, 240)
    L.connect_material_property(sh, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(sh, "EmissiveOut", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    L.connect_material_property(make_const(mat, 0.94, -40, 340), "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(make_const(mat, 0.04, -40, 410), "", u.MaterialProperty.MP_SPECULAR)
    compile_and_check_mat(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_VFX_MAT_V2: M_M16Astral_BlastDome (Dark Volumetric Obsidian Smoke + Internal Sapphire Plasma Veins)")
    return mat


def build_vfx_blast_ring_mat(tex_noise, tex_sigil) -> u.Material:
    """M_M16Astral_BlastRing V2 (Translucent, Unlit, Refraction IOR, TwoSided=True, DepthFade=12cm)
    Supersonic Air-Compression Refractive Shockwave Shell: warps background geometry physically with only a
    whisper-thin pale condensation edge (ZERO cheap glowing cyan hoop!).
    Params: BlastAge (0..1), Intensity (default 1.0)."""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_BlastRing")
    configure_vfx_translucent(mat, lit=False, two_sided=True, refraction=True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1380, -180)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -1380, -80)
    p_age = make_scalar(mat, "BlastAge", 0.0, -1380, 0)
    p_int = make_scalar(mat, "Intensity", 1.0, -1380, 80)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -940, 220)
    cam = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -940, 300)
    nrm = L.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -940, 380)
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -940, 460)
    eye = make_eye_inv(mat, -760, 560)

    uv_code = """
    return float2(UV0.x * 4.0 + Time * 0.45, UV0.y * 2.0 - BlastAge * 2.2);
    """
    uv_calc = make_custom(
        mat, "BlastRefract_UV_V2", uv_code,
        [("UV0", uv0, ""), ("Time", t_node, ""), ("BlastAge", p_age, "")],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT2,
        x=-1060, y=-80,
    )
    n_a = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "", -760, -120)

    shade_code = """
    float age = saturate(BlastAge);
    float3 vWS = normalize(Cam - P);
    float3 nWS = normalize(NrmWS);
    float ndv = saturate(abs(dot(nWS, vWS)));

    // Crisp Fresnel supersonic condensation band (interior stays crystal clear for physical optical warp!)
    float fresRim = pow(1.0 - ndv, 3.4);
    float edgeMask = saturate(VtxA);
    float fade = smoothstep(0.00, 0.08, age) * pow(1.0 - age, 1.35);

    // Whisper-thin pale ice-mist condensation + subtle dark Mach pressure shadow band
    float mist = (0.55 + 0.45 * NA.g) * fresRim * edgeMask * fade;
    float refractAmt = (0.35 + 0.65 * fresRim) * edgeMask * pow(1.0 - age, 1.15);

    float3 mistTint = lerp(float3(0.28, 0.58, 0.88), float3(0.82, 0.94, 1.00), saturate(fresRim * 1.2 + NA.r * 0.35));
    OpacOut = saturate(mist * 0.34);
    RefractOut = 1.0 + 0.20 * refractAmt * max(Intensity, 0.0);
    return mistTint * (0.85 * EyeInv);
    """
    sh = make_custom(
        mat, "BlastRefract_Shade_V2", shade_code,
        [
            ("P", wpos, ""), ("Cam", cam, ""), ("NrmWS", nrm, ""),
            ("BlastAge", p_age, ""), ("Intensity", p_int, ""), ("VtxA", vcol, "A"),
            ("NA", n_a, "RGB"), ("EyeInv", eye, ""),
        ],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        extra_outputs=[
            ("OpacOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("RefractOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
        x=-340, y=40,
    )
    df = make_depth_fade(mat, sh, "OpacOut", 12.0, -40, 220)
    L.connect_material_property(sh, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    L.connect_material_property(sh, "RefractOut", u.MaterialProperty.MP_REFRACTION)
    compile_and_check_mat(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_VFX_MAT_V2: M_M16Astral_BlastRing (Refractive Supersonic Air-Compression Shockwave)")
    return mat


def build_vfx_blast_arcs_mat(tex_noise) -> u.Material:
    """M_M16Astral_BlastArcs V2 (Additive, Unlit, TwoSided=True)
    28 razor-thin, crisp high-voltage 3D lightning bolts snapping sharply outside the dark obsidian smoke!
    Params: BlastAge (0..1), Intensity (default 1.0)."""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_BlastArcs")
    configure_vfx_additive_unlit(mat, two_sided=True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1360, -180)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -1360, -80)
    p_age = make_scalar(mat, "BlastAge", 0.0, -1360, 0)
    p_int = make_scalar(mat, "Intensity", 1.0, -1360, 80)
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -940, 320)
    eye = make_eye_inv(mat, -760, 440)

    uv_code = """
    return float2(UV0.x * 3.0 - Time * 9.5 - BlastAge * 4.0, UV0.y * 1.4 + Time * 2.5);
    """
    uv_calc = make_custom(
        mat, "BlastArcs_UV_V2", uv_code,
        [("UV0", uv0, ""), ("Time", t_node, ""), ("BlastAge", p_age, "")],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT2,
        x=-1040, y=-80,
    )
    n_a = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "", -760, -80)

    shade_code = """
    float age = saturate(BlastAge);
    float uTip = saturate(UV0.x);
    float crossD = abs(UV0.y * 2.0 - 1.0);

    // Razor-thin lightning core spine with minimal halo (ZERO bloated fog!)
    float coreSpine = exp(-pow(crossD / 0.16, 2.0));
    float auraGlow  = pow(saturate(1.0 - crossD), 2.4) * 0.28;

    float headPos = saturate(age * 6.5 + 0.18);
    float tailPos = saturate((age - 0.22) * 1.65);
    float strikeMask = smoothstep(headPos + 0.06, headPos - 0.04, uTip) * smoothstep(tailPos - 0.10, tailPos + 0.06, uTip);

    // High-frequency erratic arc strobe per bolt (VtxRGB.g phase ID)
    float phase = VtxRGB.g * 6.2831853;
    float crackle = 0.25 + 0.75 * pow(0.5 + 0.5 * sin(Time * 68.0 + phase * 5.0 + uTip * 12.0), 2.2);
    float boltFade = (1.0 - smoothstep(0.55, 1.00, age)) * saturate(VtxRGB.r);

    float3 electricBlue = float3(0.05, 0.52, 1.00);
    float3 boltWhite    = float3(0.92, 0.99, 1.00);

    float energy = (coreSpine * 1.85 + auraGlow * (0.55 + 0.65 * NA.r)) * strikeMask * crackle * boltFade;
    float3 col = lerp(electricBlue, boltWhite, saturate(coreSpine * 0.95 + NA.b * 0.35));
    return col * energy * max(Intensity, 0.0) * 3.80 * EyeInv;
    """
    sh = make_custom(
        mat, "BlastArcs_Shade_V2", shade_code,
        [
            ("UV0", uv0, ""), ("Time", t_node, ""), ("BlastAge", p_age, ""), ("Intensity", p_int, ""),
            ("VtxRGB", vcol, ""), ("NA", n_a, "RGB"), ("EyeInv", eye, ""),
        ],
        x=-340, y=40,
    )
    L.connect_material_property(sh, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    compile_and_check_mat(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_VFX_MAT_V2: M_M16Astral_BlastArcs (Razor-Thin High-Voltage 3D Bolts)")
    return mat


def build_vfx_blast_scorch_mat(tex_sigil, tex_noise) -> u.Material:
    """M_M16Astral_BlastScorch V2 (Translucent, DefaultLit Volumetric, TwoSided=True, DepthFade=4cm)
    Physical Dark Charred Carbon Blast Crater + Cooling Molten Sapphire Fracture Cracks!
    Replaces floating additive astrolabe mandala so impacts look physically scorched into marble/stone in daylight!
    Params: BlastAge (0..1), Intensity (default 1.0)."""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_BlastScorch")
    configure_vfx_translucent(mat, lit=True, two_sided=True, volumetric_lighting=True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1380, -200)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -1380, -100)
    p_age = make_scalar(mat, "BlastAge", 0.0, -1380, -20)
    p_int = make_scalar(mat, "Intensity", 1.0, -1380, 60)
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -940, 380)
    eye = make_eye_inv(mat, -760, 480)

    uv_code = """
    UVNoi = UV0 * 2.8 + float2(Time * 0.14, -Time * 0.12);
    return clamp(UV0, 0.001, 0.999);
    """
    uv_calc = make_custom(
        mat, "BlastScorch_UV_V2", uv_code,
        [("UV0", uv0, ""), ("Time", t_node, "")],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT2,
        extra_outputs=[("UVNoi", u.CustomMaterialOutputType.CMOT_FLOAT2)],
        x=-1060, y=-80,
    )
    s_map = make_tex_sample_p(mat, "TexSigil", tex_sigil, uv_calc, "", -760, -160)
    n_sh = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "UVNoi", -760, 60)

    shade_code = """
    float age = saturate(BlastAge);
    float2 p = UV0 - float2(0.5, 0.5);
    float rad = length(p) * 2.0;
    float discKill = (1.0 - smoothstep(0.92, 1.00, rad)) * saturate(VtxA);

    // T_M16Astral_BlastSigil_2K V2:
    //   R = Organic irregular carbonized blast crater soot mask
    //   G = Jagged radial molten plasma fracture cracks
    //   B = Turbulent soot & fracture erosion dissolve mask
    float craterMask = saturate(SMap.r);
    float crackMask  = saturate(SMap.g);
    float erodeMask  = saturate(SMap.b * 0.72 + Noi.g * 0.28);

    // Rapid blast radial stamp reveal right at detonation
    float revealR = lerp(0.18, 1.08, saturate(age * 6.5));
    float reveal = smoothstep(revealR + 0.06, revealR - 0.14, rad);

    // Charred soot holds dark and grounded across most of the blast, then dissipates smoothly at tail (0.62..1.00)
    float sootFade = smoothstep(0.02, 0.06, age) * (1.0 - smoothstep(0.64, 1.00, age));
    float sootAlive = smoothstep(smoothstep(0.58, 1.00, age) - 0.15, smoothstep(0.58, 1.00, age) + 0.15, erodeMask);

    // Molten sapphire cracks burn blinding hot early then cool from outer rim inward!
    float crackCool = exp(-pow(age / 0.58, 1.45)) * (1.0 - smoothstep(0.68, 0.96, age));
    float crackHeat = saturate(crackMask * (0.45 + 0.85 * crackCool) * (0.80 + 0.35 * Noi.r));

    float3 deepCobalt   = float3(0.015, 0.18, 0.92);
    float3 electricCyan = float3(0.08,  0.70, 1.00);
    float3 moltenWhite  = float3(0.90,  0.99, 1.00);

    float3 em = float3(0.0, 0.0, 0.0);
    em += deepCobalt   * smoothstep(0.08, 0.40, crackHeat) * 1.45;
    em += electricCyan * smoothstep(0.32, 0.72, crackHeat) * 2.95;
    em += moltenWhite  * smoothstep(0.68, 0.95, crackHeat) * 4.10 * exp(-age * 2.8);

    // Dark charred obsidian carbon base (looks razor physical on white marble daylight!)
    float3 charBase = lerp(float3(0.008, 0.010, 0.016), float3(0.028, 0.032, 0.044), saturate(rad * 0.85));

    EmissiveOut = em * reveal * discKill * max(Intensity, 0.0) * EyeInv;
    OpacOut = saturate((craterMask * 0.90 * sootAlive + crackMask * crackCool * 0.85) * reveal * discKill * sootFade);
    return charBase;
    """
    sh = make_custom(
        mat, "BlastScorch_Shade_V2", shade_code,
        [
            ("UV0", uv0, ""), ("BlastAge", p_age, ""), ("Intensity", p_int, ""), ("VtxA", vcol, "A"),
            ("SMap", s_map, "RGB"), ("Noi", n_sh, "RGB"), ("EyeInv", eye, ""),
        ],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        extra_outputs=[
            ("EmissiveOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OpacOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
        x=-320, y=40,
    )
    df = make_depth_fade(mat, sh, "OpacOut", 4.0, -40, 220)
    L.connect_material_property(sh, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(sh, "EmissiveOut", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    L.connect_material_property(make_const(mat, 0.92, -40, 320), "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(make_const(mat, 0.04, -40, 390), "", u.MaterialProperty.MP_SPECULAR)
    compile_and_check_mat(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_VFX_MAT_V2: M_M16Astral_BlastScorch (Dark Charred Carbon Crater + Molten Sapphire Cracks)")
    return mat


def build_vfx_core_vent_plume_mat(tex_noise) -> u.Material:
    """M_M16Astral_CoreVentPlume (Additive, Unlit, TwoSided=True)
    Rising curved sapphire cooling plasma vapor wisps inside open diamond cavity during Core Swap!
    Params: VentAlpha (0..1), CoreSpent (0..1)."""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_CoreVentPlume")
    configure_vfx_additive_unlit(mat, two_sided=True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1360, -180)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -1360, -80)
    p_vent = make_scalar(mat, "VentAlpha", 0.0, -1360, 0)
    p_spent = make_scalar(mat, "CoreSpent", 0.0, -1360, 80)
    wpos = L.create_material_expression(mat, u.MaterialExpressionWorldPosition, -940, 220)
    cam = L.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -940, 300)
    nrm = L.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -940, 380)
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -940, 460)
    eye = make_eye_inv(mat, -760, 560)

    uv_code = """
    float v = 1.0 - saturate(UV0.y); // 0=cavity bottom -> 1=rising wispy crest
    UVB = float2(UV0.x * 2.2 - Time * 0.42, v * 1.8 - Time * 1.45);
    return float2(UV0.x * 1.5 + Time * 0.28, v * 1.2 - Time * 2.15);
    """
    uv_calc = make_custom(
        mat, "CoreVentPlume_UV", uv_code,
        [("UV0", uv0, ""), ("Time", t_node, "")],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT2,
        extra_outputs=[("UVB", u.CustomMaterialOutputType.CMOT_FLOAT2)],
        x=-1040, y=-80,
    )
    n_a = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "", -760, -140)
    n_b = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "UVB", -760, 40)

    shade_code = """
    float vent = saturate(VentAlpha);
    if (vent < 0.001) return float3(0.0, 0.0, 0.0);
    float spent = saturate(CoreSpent);

    float3 vWS = normalize(Cam - P);
    float3 nWS = normalize(NrmWS);
    float viewSoft = smoothstep(0.06, 0.50, abs(dot(nWS, vWS)));

    float v = 1.0 - saturate(UV0.y);
    float wisp = saturate(NA.g * 0.65 + NB.g * 0.50);
    float filaments = pow(saturate(NA.r * 0.55 + NB.r * 0.45), 1.4);
    float sparks = pow(saturate(NA.b + NB.b * 0.8), 1.5);

    // Smooth feathery vapor fade near boundaries (ZERO hard quad edge in 1P close-up reload!)
    float isRibbon = smoothstep(0.50, 0.75, VtxRGB.g);
    float shape = lerp(pow(saturate(abs(dot(nWS, vWS))), 1.5) * 0.75, pow(saturate(VtxA), 1.35) * viewSoft, isRibbon);

    // Cryo-sapphire mist shifts slightly warmer/ember-violet when CoreSpent=1 (superheated spent core vent!)
    float3 cryoBlue    = float3(0.05, 0.52, 1.00);
    float3 cryoMist    = float3(0.62, 0.94, 1.00);
    float3 spentSteam  = float3(0.52, 0.34, 0.78);
    float3 spentEmber  = float3(0.95, 0.46, 0.16);

    float3 baseTint = lerp(cryoBlue, spentSteam, spent * 0.65);
    float3 hiTint   = lerp(cryoMist, spentEmber, spent * 0.55);

    float density = (wisp * 0.85 + filaments * 0.55 + sparks * 0.90) * shape * lerp(1.0, 0.35, v);
    float3 col = lerp(baseTint, hiTint, saturate(filaments * 0.65 + sparks * 0.85 + (1.0 - v) * 0.35));
    return col * density * vent * 2.15 * EyeInv;
    """
    sh = make_custom(
        mat, "CoreVentPlume_Shade", shade_code,
        [
            ("UV0", uv0, ""), ("P", wpos, ""), ("Cam", cam, ""), ("NrmWS", nrm, ""),
            ("VentAlpha", p_vent, ""), ("CoreSpent", p_spent, ""),
            ("VtxRGB", vcol, ""), ("VtxA", vcol, "A"),
            ("NA", n_a, "RGB"), ("NB", n_b, "RGB"), ("EyeInv", eye, ""),
        ],
        x=-340, y=60,
    )
    L.connect_material_property(sh, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_VFX_MAT: M_M16Astral_CoreVentPlume")
    return mat


# ─────────────────────────────────────────────────────────────────────────────
# 3B. V2 Niagara Sprite Materials + 4-Emitter UE 5.8 Niagara System (NS_M16Astral_PlasmaExplosion)
# ─────────────────────────────────────────────────────────────────────────────
def build_niagara_smoke_mat(tex_pyro, tex_noise) -> u.Material:
    """M_M16Astral_NiagaraSmoke (Translucent, DefaultLit Volumetric, MATUSAGE_NIAGARA_SPRITES, DepthFade=18cm)
    Billowing dark obsidian-indigo pyroclastic smoke sprites lit from inside by glowing sapphire plasma heat!"""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_NiagaraSmoke")
    configure_vfx_translucent(mat, lit=True, two_sided=True, volumetric_lighting=True, niagara_sprites=True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1380, -180)
    p_col = L.create_material_expression(mat, u.MaterialExpressionParticleColor, -1380, -40)
    p_age = L.create_material_expression(mat, u.MaterialExpressionParticleRelativeTime, -1380, 100)
    p_dyn = L.create_material_expression(mat, u.MaterialExpressionDynamicParameter, -1380, 200)
    try:
        p_dyn.set_editor_property("param_names", ["SmokeSeed", "InternalHeat", "CurlVar", "UnusedW"])
    except Exception:
        pass
    eye = make_eye_inv(mat, -760, 480)

    uv_code = """
    float2 q = UV0 - float2(0.5, 0.5);
    float Seed = Dyn.x;
    float ang = Seed * 6.2831853 + Age * (Seed > 0.5 ? 0.55 : -0.55);
    float c = cos(ang), s = sin(ang);
    float2 rq = float2(q.x * c - q.y * s, q.x * s + q.y * c) + float2(0.5, 0.5);
    UVB = rq * 1.45 + float2(Seed * 1.7 - Age * 0.28, Seed * 2.3 - Age * 0.36);
    return rq * 0.92 + float2(Seed * 3.1, Seed * 1.3 - Age * 0.22);
    """
    uv_calc = make_custom(
        mat, "NiagaraSmoke_UV", uv_code,
        [("UV0", uv0, ""), ("Age", p_age, ""), ("Dyn", p_dyn, "RGBA")],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT2,
        extra_outputs=[("UVB", u.CustomMaterialOutputType.CMOT_FLOAT2)],
        x=-1040, y=-80,
    )
    p_a = make_tex_sample_p(mat, "TexPyro", tex_pyro, uv_calc, "", -760, -160)
    n_b = make_tex_sample_p(mat, "TexNoise", tex_noise, uv_calc, "UVB", -760, 40)

    shade_code = """
    float2 q = (UV0 - float2(0.5, 0.5)) * 2.0;
    float r = length(q);
    float radialSoft = pow(saturate(1.0 - smoothstep(0.18, 0.96, r)), 1.35);

    float dens = saturate(PA.r * 0.72 + NB.g * 0.35);
    float innerHeatMap = saturate(PA.g * 0.75 + NB.r * 0.35);

    // Convective billowing smoke density with irregular eroded puff silhouette
    float puff = smoothstep(lerp(0.16, 0.54, saturate(Age)), 0.78, dens * radialSoft * 1.45);

    // Directional top-lit dark obsidian smoke shading on sprite disk for crisp 3D volume in bright daylight!
    float topLight = saturate(0.55 - q.y * 0.48);
    float3 smokeBase = lerp(PCol * 0.45, PCol * 1.65 + float3(0.032, 0.042, 0.068), topLight);

    // Internal electric-sapphire plasma core glow (strongest near center & early life via Dyn.y = InternalHeat!)
    float coreZone = exp(-pow(r / 0.56, 2.0));
    float fireMask = saturate(coreZone * innerHeatMap * saturate(Dyn.y) * 1.55);
    float3 fireCol = lerp(float3(0.02, 0.24, 0.96), float3(0.16, 0.78, 1.00), saturate(fireMask * 1.25));
    fireCol = lerp(fireCol, float3(0.92, 0.99, 1.00), smoothstep(0.65, 0.95, fireMask));

    EmissiveOut = fireCol * fireMask * puff * 3.25 * EyeInv;
    OpacOut = saturate(puff * saturate(PAlpha));
    return smokeBase;
    """
    sh = make_custom(
        mat, "NiagaraSmoke_Shade", shade_code,
        [
            ("UV0", uv0, ""), ("Age", p_age, ""), ("PCol", p_col, "RGB"), ("PAlpha", p_col, "A"),
            ("Dyn", p_dyn, "RGBA"), ("PA", p_a, "RGB"), ("NB", n_b, "RGB"), ("EyeInv", eye, ""),
        ],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        extra_outputs=[
            ("EmissiveOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OpacOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
        x=-340, y=40,
    )
    df = make_depth_fade(mat, sh, "OpacOut", 18.0, -40, 220)
    L.connect_material_property(sh, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(sh, "EmissiveOut", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    L.connect_material_property(make_const(mat, 0.95, -40, 320), "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(make_const(mat, 0.03, -40, 390), "", u.MaterialProperty.MP_SPECULAR)
    compile_and_check_mat(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_NIAGARA_MAT: M_M16Astral_NiagaraSmoke")
    return mat


def build_niagara_sparks_mat() -> u.Material:
    """M_M16Astral_NiagaraSparks (Additive, Unlit, MATUSAGE_NIAGARA_SPRITES)
    Razor-sharp velocity-aligned ballistic blue-white plasma spark streaks."""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_NiagaraSparks")
    configure_vfx_additive_unlit(mat, two_sided=True, niagara_sprites=True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -120)
    p_col = L.create_material_expression(mat, u.MaterialExpressionParticleColor, -980, 20)
    eye = make_eye_inv(mat, -760, 180)

    shade_code = """
    float2 q = (UV0 - float2(0.5, 0.5)) * 2.0;
    // Velocity-aligned streak: tight width along X, crisp comet-tapered length along Y
    float widthCore = exp(-pow(q.x / 0.22, 2.0));
    float widthAura = exp(-pow(q.x / 0.62, 2.0)) * 0.35;
    float lenProfile = exp(-pow((q.y + 0.12) / 0.72, 2.0)) * (1.0 - smoothstep(0.85, 1.0, abs(q.y)));
    float spark = (widthCore * 1.45 + widthAura) * lenProfile;
    float3 hotWhite = float3(0.94, 0.99, 1.00);
    float3 col = lerp(PCol, hotWhite, saturate(widthCore * 0.78));
    return col * spark * saturate(PAlpha) * 4.50 * EyeInv;
    """
    sh = make_custom(
        mat, "NiagaraSparks_Shade", shade_code,
        [("UV0", uv0, ""), ("PCol", p_col, "RGB"), ("PAlpha", p_col, "A"), ("EyeInv", eye, "")],
        x=-340, y=20,
    )
    L.connect_material_property(sh, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    compile_and_check_mat(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_NIAGARA_MAT: M_M16Astral_NiagaraSparks")
    return mat


def build_niagara_shards_mat() -> u.Material:
    """M_M16Astral_NiagaraShards (Translucent, DefaultLit Volumetric, MATUSAGE_NIAGARA_SPRITES)
    Tumbling dark charred angular debris shards with glowing molten blue-cyan fractured rims!"""
    mat = get_or_create_mat(VFX_MAT_GAME, "M_M16Astral_NiagaraShards")
    configure_vfx_translucent(mat, lit=True, two_sided=True, volumetric_lighting=True, niagara_sprites=True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -140)
    p_col = L.create_material_expression(mat, u.MaterialExpressionParticleColor, -980, -20)
    p_dyn = L.create_material_expression(mat, u.MaterialExpressionDynamicParameter, -980, 120)
    try:
        p_dyn.set_editor_property("param_names", ["ShardSeed", "RimHeat", "Aspect", "UnusedW"])
    except Exception:
        pass
    eye = make_eye_inv(mat, -760, 260)

    shade_code = """
    float2 q = (UV0 - float2(0.5, 0.5)) * 2.0;
    float ang = atan2(q.y, q.x);
    float rad = length(q);
    float Seed = Dyn.x;
    float Heat = saturate(Dyn.y);
    // Procedural jagged angular rock/metal shard silhouette per particle Seed!
    float poly = 0.62 + 0.16 * cos(ang * 3.0 + Seed * 6.283) + 0.12 * sin(ang * 5.0 - Seed * 11.4) + 0.06 * cos(ang * 7.0 + Seed * 19.0);
    float inside = 1.0 - smoothstep(poly - 0.06, poly + 0.02, rad);
    float hotRim = smoothstep(poly - 0.24, poly - 0.04, rad) * inside;

    float3 charBody = float3(0.015, 0.019, 0.030);
    float3 moltenRim = lerp(float3(0.05, 0.48, 1.00), float3(0.86, 0.98, 1.00), saturate(Heat * 0.9));

    EmissiveOut = moltenRim * hotRim * Heat * 3.60 * EyeInv;
    OpacOut = saturate(inside * saturate(PAlpha));
    return charBody;
    """
    sh = make_custom(
        mat, "NiagaraShards_Shade", shade_code,
        [("UV0", uv0, ""), ("PAlpha", p_col, "A"), ("Dyn", p_dyn, "RGBA"), ("EyeInv", eye, "")],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        extra_outputs=[
            ("EmissiveOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("OpacOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ],
        x=-340, y=20,
    )
    L.connect_material_property(sh, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(sh, "EmissiveOut", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(sh, "OpacOut", u.MaterialProperty.MP_OPACITY)
    L.connect_material_property(make_const(mat, 0.72, -40, 220), "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(make_const(mat, 0.12, -40, 290), "", u.MaterialProperty.MP_SPECULAR)
    compile_and_check_mat(mat)
    E.set_metadata_tag(mat, "M16AstralVfxRev", REV_TAG)
    persist(mat)
    u.log("BUILT_NIAGARA_MAT: M_M16Astral_NiagaraShards")
    return mat


def build_niagara_plasma_explosion(mat_smoke, mat_sparks, mat_shards) -> u.NiagaraSystem:
    """Build & compile 4-Emitter UE 5.8 Niagara System NS_M16Astral_PlasmaExplosion:
      1. PlasmaSmokePlumes   (20 dark obsidian pyroclastic smoke sprites lit internally by sapphire fire)
      2. BallisticIonSparks  (72 velocity-aligned parabolic electric-blue/white plasma streaks with gravity)
      3. PlasmaShardsDebris  (30 tumbling angular charred debris shards with glowing molten blue rims)
      4. GroundShockDust     (16 fast impact-plane shockwave dust plumes anchoring blast to marble/walls)
    CPU Sim, LocalSpace=True (align Z to ImpactNormal), 0 shadows, 140m cull, compiled via RainAssetEditor.compile_rain!"""
    import sys as _sys
    skills_dir = str(Path(u.Paths.project_dir()) / "Tools" / "Skills")
    if skills_dir not in _sys.path:
        _sys.path.insert(0, skills_dir)
    from build_fireball_assets import API, ref, emitters, setdata, put, assignments
    from build_fireball_flames import trim, FLOAT, VEC2, VEC3, POSITION, COLOR
    from build_fireball_slow_burn import smooth

    VEC4 = "/Script/CoreUObject.Vector4f"
    ENUM = "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum"
    HL = "/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression"

    E.make_directory(VFX_GAME)
    sys_name = "NS_M16Astral_PlasmaExplosion"
    sys_path = f"{VFX_GAME}/{sys_name}"
    if E.does_asset_exist(sys_path):
        system = u.load_asset(sys_path)
    else:
        system = A.create_asset(sys_name, VFX_GAME, u.NiagaraSystem, u.NiagaraSystemFactoryNew())
    if not isinstance(system, u.NiagaraSystem):
        raise RuntimeError(f"Cannot create NiagaraSystem {sys_path}")

    ne_core = u.load_asset("/Game/NiagaraExamples/FX_Explosions/Emitters/NE_Core")
    lifecycle_src = u.load_asset("/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small")
    if not (ne_core and lifecycle_src):
        raise RuntimeError("Missing Niagara base templates NE_Core / NS_Explosion_Small!")

    lifecycle = {
        k: str(u.RainAssetEditor.read_input(lifecycle_src, "Explosion", "EmitterUpdateScript", "EmitterState", k))
        for k in ("Life Cycle Mode", "Loop Behavior")
    }
    lifecycle["Life Cycle Mode"] = lifecycle["Life Cycle Mode"].replace("NewEnumerator0", "NewEnumerator1").replace('"System"', '"Self"')
    lifecycle["Loop Behavior"] = lifecycle["Loop Behavior"].replace("NewEnumerator0", "NewEnumerator1").replace('"Infinite"', '"Once"')

    emitter_names = ["PlasmaSmokePlumes", "BallisticIonSparks", "PlasmaShardsDebris", "GroundShockDust"]
    for existing in list(emitters(system)):
        API.call_method("RemoveEmitter", (ref(system, existing),))
    for nm in emitter_names:
        for script in ("ParticleSpawnScript", "ParticleUpdateScript", "EmitterSpawnScript", "EmitterUpdateScript"):
            E.remove_metadata_tag(system, f"Fireball.Assignments.{nm}.{script}")

    phase = "frac(sin(float(Engine.System.RandomSeed)*0.00017)*43758.5453)"
    dist = "Engine.Owner.LODDistance"
    dist_fade = f"saturate((14000-{dist})/3000)"
    a, n = "Particles.Age", "Particles.NormalizedAge"

    def make_streams(salt: float):
        s1 = f"frac(float(Particles.UniqueID)*0.61803398875+{phase}+{salt})"
        s2 = f"frac(float(Particles.UniqueID)*0.41421356237+{phase}*0.731+{salt}*0.37)"
        s3 = f"frac(float(Particles.UniqueID)*0.75487766623+{phase}*0.411+{salt}*0.59)"
        return s1, s2, s3

    def setup_burst_emitter(name: str, mat, count: int, spawn_time: float, align: str = "Unaligned"):
        API.call_method("AddEmitter", (system, ne_core, name))
        trim(system, name, {
            "EmitterUpdateScript": ["EmitterState"],
            "ParticleSpawnScript": ["InitializeParticle"],
            "ParticleUpdateScript": ["ParticleState"],
        })
        setdata("SetEmitterData", u.NiagaraExt_EmitterData, ref(system, name), {
            "bLocalSpace": True, "SimTarget": "CPUSim", "bInterpolatedSpawning": False,
        })
        setdata("SetRendererData", u.NiagaraExt_RendererData, ref(system, name, renderer=0), {
            "Material": mat.get_path_name(),
            "MaterialUserParamBinding": {"Parameter": {"Name": "None"}},
            "SubImageSize": {"X": 1, "Y": 1},
            "bSubImageBlend": False,
            "PivotInUVSpace": {"X": 0.5, "Y": 0.5},
            "Alignment": align,
            "FacingMode": "FaceCamera",
            "bCastShadows": False,
            "CutoutTexture": None,
            "bUseMaterialCutoutTexture": False,
            "bEnableCameraDistanceCulling": True,
            "MinCameraDistance": 0,
            "MaxCameraDistance": 14000,
        })
        for k, v in lifecycle.items():
            put(system, name, "EmitterUpdateScript", "EmitterState", k, v, ENUM)
        put(system, name, "EmitterUpdateScript", "EmitterState", "Loop Duration", "(Value=2.2)")
        API.call_method("AddModule", (ref(system, name, "EmitterUpdateScript"), u.load_asset("/Niagara/Modules/Emitter/SpawnBurst_Instantaneous")))
        cnt_expr = f"({dist}<5500?{count}:({dist}<14000?{max(4, count//2)}:0))"
        put(system, name, "EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Count", f'(HlslExpression="{cnt_expr}")', HL)
        put(system, name, "EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Time", f"(Value={spawn_time})")

    # 1) PlasmaSmokePlumes: 20 dark billowing obsidian-indigo clouds lit internally by sapphire plasma fire!
    setup_burst_emitter("PlasmaSmokePlumes", mat_smoke, count=20, spawn_time=0.062, align="Unaligned")
    s1, s2, s3 = make_streams(0.11)
    th = f"({s1}*6.2831853)"
    rad = f"((32+185*{s2})*(1-exp(-{a}*2.65)))"
    rise = f"((22+125*{s3})*(1-exp(-{a}*1.75))+36*{a})"
    pos_smoke = f"float3(cos({th})*{rad},sin({th})*{rad},14+{rise})"
    env_smoke = smooth("0", ".08", n) + "*(1-" + smooth(".42", "1", n) + ")"
    heat_smoke = f"pow(saturate(1-{n}*1.85),1.55)"
    smoke_common = {
        "Particles.Position": (POSITION, pos_smoke),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteSize": (VEC2, f"float2(120,120)*(0.62+1.08*pow({n},0.72))*(0.80+0.42*{s3})"),
        "Particles.SpriteRotation": (FLOAT, f"({s2}-0.5)*6.283+{a}*({s3}-0.5)*0.65"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.Color": (COLOR, f"float4(0.024+0.028*{n},0.032+0.032*{n},0.056+0.036*{n},0.74*{env_smoke}*{dist_fade})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({s1},{heat_smoke},{s2},0)"),
    }
    assignments(system, "PlasmaSmokePlumes", "ParticleSpawnScript", {"Particles.Lifetime": (FLOAT, f"1.10+0.60*{s1}"), **smoke_common})
    assignments(system, "PlasmaSmokePlumes", "ParticleUpdateScript", smoke_common)

    # 2) BallisticIonSparks: 72 velocity-aligned parabolic electric-blue/white plasma spark streaks!
    setup_burst_emitter("BallisticIonSparks", mat_sparks, count=72, spawn_time=0.064, align="VelocityAligned")
    s1, s2, s3 = make_streams(0.37)
    th = f"({s1}*6.2831853)"
    elev = f"(0.12+0.84*{s2})"
    xyr = f"sqrt(max(0.01,1-{elev}*{elev}))"
    dvec = f"float3(cos({th})*{xyr},sin({th})*{xyr},{elev})"
    spd0 = f"(760+980*{s3})"
    drag = "2.55"
    pos_spark = f"({dvec}*(16+{spd0}*(1-exp(-{a}*{drag}))/{drag})+float3(0,0,-290*{a}*{a}))"
    vel_spark = f"({dvec}*({spd0}*exp(-{a}*{drag}))+float3(0,0,-580*{a}))"
    env_spark = smooth("0", ".05", n) + "*(1-" + smooth(".55", "1", n) + ")"
    flicker_s = f"(0.68+0.32*sin({a}*52+{s1}*24))"
    spark_common = {
        "Particles.Position": (POSITION, pos_spark),
        "Particles.Velocity": (VEC3, vel_spark),
        "Particles.SpriteSize": (VEC2, f"float2(5.5+4.5*{s2},42+36*{s3})*(1-0.48*{n})"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.Color": (COLOR, f"float4(lerp(float3(0.45,0.92,1.0),float3(0.05,0.42,1.0),{n}),{env_spark}*{flicker_s}*{dist_fade})"),
    }
    assignments(system, "BallisticIonSparks", "ParticleSpawnScript", {"Particles.Lifetime": (FLOAT, f"0.34+0.58*{s1}"), **spark_common})
    assignments(system, "BallisticIonSparks", "ParticleUpdateScript", spark_common)

    # 3) PlasmaShardsDebris: 30 tumbling dark charred angular debris shards with cooling molten-blue rims!
    setup_burst_emitter("PlasmaShardsDebris", mat_shards, count=30, spawn_time=0.064, align="Unaligned")
    s1, s2, s3 = make_streams(0.63)
    th = f"({s1}*6.2831853)"
    elev = f"(0.18+0.78*{s2})"
    xyr = f"sqrt(max(0.01,1-{elev}*{elev}))"
    dvec = f"float3(cos({th})*{xyr},sin({th})*{xyr},{elev})"
    spd_d = f"(460+640*{s3})"
    pos_shard = f"({dvec}*(18+{spd_d}*(1-exp(-{a}*1.75))/1.75)+float3(0,0,-440*{a}*{a}))"
    env_shard = smooth("0", ".04", n) + "*(1-" + smooth(".68", "1", n) + ")"
    heat_shard = f"pow(saturate(1-{n}*1.45),1.55)"
    shard_common = {
        "Particles.Position": (POSITION, pos_shard),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteSize": (VEC2, f"float2(15+16*{s2},19+18*{s3})*(1-0.25*{n})"),
        "Particles.SpriteRotation": (FLOAT, f"{s1}*6.283+{a}*({s2}-0.5)*15.0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.Color": (COLOR, f"float4(1,1,1,0.92*{env_shard}*{dist_fade})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({s1},{heat_shard},{s3},0)"),
    }
    assignments(system, "PlasmaShardsDebris", "ParticleSpawnScript", {"Particles.Lifetime": (FLOAT, f"0.58+0.62*{s1}"), **shard_common})
    assignments(system, "PlasmaShardsDebris", "ParticleUpdateScript", shard_common)

    # 4) GroundShockDust: 16 fast impact-plane shockwave dust plumes skimming across floor/wall!
    setup_burst_emitter("GroundShockDust", mat_smoke, count=16, spawn_time=0.068, align="Unaligned")
    s1, s2, s3 = make_streams(0.89)
    th = f"({s1}*6.2831853)"
    rad_g = f"(36+(255+105*{s2})*(1-exp(-{a}*3.35)))"
    pos_gd = f"float3(cos({th})*{rad_g},sin({th})*{rad_g},16+32*{n}+18*{s3})"
    env_gd = smooth("0", ".08", n) + "*(1-" + smooth(".38", "1", n) + ")"
    heat_gd = f"pow(saturate(1-{n}*2.5),1.8)*0.55"
    gd_common = {
        "Particles.Position": (POSITION, pos_gd),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteSize": (VEC2, f"float2(128,88)*(0.68+1.12*{n})*(0.85+0.30*{s3})"),
        "Particles.SpriteRotation": (FLOAT, f"({s2}-0.5)*1.2+{a}*({s3}-0.5)*0.45"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.Color": (COLOR, f"float4(0.052,0.062,0.088,0.56*{env_gd}*{dist_fade})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({s1},{heat_gd},{s2},0)"),
    }
    assignments(system, "GroundShockDust", "ParticleSpawnScript", {"Particles.Lifetime": (FLOAT, f"0.68+0.46*{s1}"), **gd_common})
    assignments(system, "GroundShockDust", "ParticleUpdateScript", gd_common)

    system.set_editor_property("fixed_bounds", u.Box(min=u.Vector(-520.0, -520.0, -240.0), max=u.Vector(520.0, 520.0, 560.0)))
    if not u.RainAssetEditor.compile_rain(system):
        raise RuntimeError(f"Niagara VectorVM compilation failed for {sys_path}!")
    E.set_metadata_tag(system, "M16AstralVfxRev", REV_TAG)
    persist(system)
    u.log(f"BUILT_NIAGARA_SYSTEM: {system.get_path_name()} (4 emitters: Smoke/Sparks/Shards/GroundDust, VectorVM OK!)")
    return system


# ─────────────────────────────────────────────────────────────────────────────
# 4. Upgrade Existing 4 Weapon Materials (100% Idle-Preserving + Charge/Spent Reactive!)
# ─────────────────────────────────────────────────────────────────────────────
def upgrade_starcore_material() -> u.Material:
    """Upgrade M_M16Astral_StarCore:
      Existing: Overdrive (0.0)
      Added:    ChargeAlpha (0.0), ChargeFlicker (0.0), CoreSpent (0.0), AdsDim (1.0)
      Usage:    BOTH SkeletalMesh (SK_M16_AstralOrrery_Manny) AND StaticMesh (SM_M16Astral_OrbCore)!"""
    hlsl = """
    float3 V = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float ndv = saturate(abs(V.z));
    float fres = pow(1.0 - ndv, 2.2);

    float od    = saturate(Overdrive);
    float chg   = saturate(ChargeAlpha);
    float flk   = saturate(ChargeFlicker);
    float spent = saturate(CoreSpent);
    float ads   = clamp(AdsDim, 0.25, 1.0);

    // Swirling plasma accelerates fiercely during 1.50s charge and slows to dying embers when spent!
    float swirlSpd = lerp(0.42 + od * 1.35 + chg * 3.10, 0.14, spent);
    float t1 = Time * swirlSpd;
    float2 u1 = UV0 * 5.0 + float2(t1, -t1 * 0.6);
    float2 u2 = UV0 * 9.5 + float2(-t1 * 1.25, t1 * 0.85);
    float w1 = sin(u1.x * 6.283 + cos(u1.y * 5.2 + t1)) * 0.5 + 0.5;
    float w2 = sin(u2.y * 6.283 - sin(u2.x * 6.4 - t1 * 1.4)) * 0.5 + 0.5;
    float plasma = saturate(w1 * 0.55 + w2 * 0.45);
    float flare = pow(saturate(ndv * 0.65 + plasma * 0.52), 2.1);

    // Active Star-Sapphire state (at chg=0, spent=0 -> 100% identical to approved V4 idle beauty!)
    float3 deepCol = float3(0.012, 0.08, 0.44);
    float3 midCol  = float3(0.05,  0.48, 1.00);
    float3 hotCol  = float3(0.76,  0.96, 1.00);
    float3 blazeW  = float3(0.92,  0.99, 1.00);

    float3 activeBase = lerp(deepCol, midCol, saturate(plasma * 0.7 + fres * 0.5));
    float3 activeEm   = lerp(deepCol, midCol, saturate(plasma * 0.65 + fres * 0.55));
    activeEm = lerp(activeEm, hotCol, saturate(flare * 0.88 + fres * 0.35 + chg * 0.45));
    activeEm = lerp(activeEm, blazeW, saturate(pow(chg, 1.35) * (0.45 + 0.55 * plasma) + flk * 0.42));

    float strobe = 1.0 + flk * (0.45 + 0.65 * sin(Time * 62.0 + plasma * 7.0));
    float activePulse = (1.0 + 0.14 * sin(Time * (3.8 + chg * 14.0)) + od * 1.45 + chg * 3.45) * strobe;
    float3 activeFinal = activeEm * (3.2 * activePulse);

    // Spent Extracted Core state (CoreSpent -> 1): dark smoldering indigo-charcoal orb with dying amber-crimson cracks!
    float crackLine = pow(saturate(1.0 - abs(w1 - w2) * 3.8), 3.6);
    float dyingBreath = 0.72 + 0.28 * sin(Time * 2.4 + w1 * 4.0);
    float3 spentBase  = float3(0.014, 0.016, 0.036);
    float3 spentEmber = lerp(float3(0.06, 0.03, 0.12), float3(0.82, 0.20, 0.03), crackLine) * dyingBreath;
    float3 spentFinal = spentEmber * (0.55 + 1.15 * crackLine);

    float3 baseC = lerp(activeBase, spentBase, spent);
    Emissive = lerp(activeFinal, spentFinal, spent) * ads * EyeInv;
    return baseC;
    """
    mat = get_or_create_mat(MAT_GAME, "M_M16Astral_StarCore")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    set_mat_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
    set_mat_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH, True)

    attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 260, 0)
    if not L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError("Failed MP_MATERIAL_ATTRIBUTES on M_M16Astral_StarCore")

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -200)
    cam_ts = make_view_ts(mat, -980, -100)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -980, 0)
    p_od = make_scalar(mat, "Overdrive", 0.0, -980, 80)
    p_chg = make_scalar(mat, "ChargeAlpha", 0.0, -980, 160)
    p_flk = make_scalar(mat, "ChargeFlicker", 0.0, -980, 240)
    p_spt = make_scalar(mat, "CoreSpent", 0.0, -980, 320)
    p_ads = make_scalar(mat, "AdsDim", 1.0, -980, 400)
    eye = make_eye_inv(mat, -760, 500, 0.45, 1.55)

    custom = make_custom(
        mat, "M16Astral_StarCore_Plasma_V2", hlsl,
        [
            ("UV0", uv0, ""), ("ViewTS", cam_ts, ""), ("Time", t_node, ""),
            ("Overdrive", p_od, ""), ("ChargeAlpha", p_chg, ""),
            ("ChargeFlicker", p_flk, ""), ("CoreSpent", p_spt, ""), ("AdsDim", p_ads, ""),
            ("EyeInv", eye, ""),
        ],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        extra_outputs=[("Emissive", u.CustomMaterialOutputType.CMOT_FLOAT3)],
        x=-420, y=40,
    )

    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, 100)
    c_met.set_editor_property("r", 0.15)
    c_rgh = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, 160)
    c_rgh.set_editor_property("r", 0.04)
    c_cc = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, 220)
    c_cc.set_editor_property("r", 1.0)
    c_ccr = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, 280)
    c_ccr.set_editor_property("r", 0.02)

    wire(custom, "", attrs, "BaseColor")
    wire(c_met, "", attrs, "Metallic")
    wire(c_rgh, "", attrs, "Roughness")
    wire_any(c_cc, "", attrs, ("ClearCoat", "CustomData0"))
    wire_any(c_ccr, "", attrs, ("ClearCoatRoughness", "CustomData1"))
    wire(custom, "Emissive", attrs, "EmissiveColor")

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralRev", REV_TAG)
    persist(mat)
    u.log("UPGRADED_MAT: M_M16Astral_StarCore (+ChargeAlpha/ChargeFlicker/CoreSpent/AdsDim, Skel+Static)")
    return mat


def upgrade_waveguide_material() -> u.Material:
    """Upgrade M_M16Astral_Waveguide:
      Existing: Overdrive (0.0)
      Added:    ChargeAlpha (0.0), ChargeFlicker (0.0), CoreSpent (0.0), AdsDim (1.0)"""
    hlsl = """
    float3 V = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float ndv = saturate(abs(V.z));
    float core = pow(ndv, 1.35);

    float od    = saturate(Overdrive);
    float chg   = saturate(ChargeAlpha);
    float flk   = saturate(ChargeFlicker);
    float spent = saturate(CoreSpent);
    float ads   = clamp(AdsDim, 0.25, 1.0);

    float3 edgeCol = float3(0.012, 0.12, 0.56);
    float3 midCol  = float3(0.06,  0.52, 1.00);
    float3 hotCol  = float3(0.60,  0.94, 1.00);
    float3 peakW   = float3(0.90,  0.99, 1.00);

    // Idle (chg=0, flk=0, spent=0) matches V4 100%; charging surges forward waves & intense plasma flicker!
    float waveSpd = 3.2 + od * 6.0 + chg * 22.0;
    float waveAmp = 0.08 + chg * 0.26;
    float flow = (1.0 - waveAmp) + waveAmp * sin(UV0.x * 16.0 - Time * waveSpd);
    float strobe = 1.0 + flk * (0.50 + 0.65 * sin(Time * 66.0 - UV0.x * 18.0));

    float3 col = lerp(edgeCol, midCol, saturate(core * 1.4));
    col = lerp(col, hotCol, saturate(pow(core, 2.2) + chg * 0.35));
    col = lerp(col, peakW, saturate(pow(chg, 1.5) * 0.55 + flk * 0.45));

    float activeBoost = (2.8 + od * 3.4 + chg * 6.4) * flow * strobe;
    // Empty-cavity standby during Core Swap: dims cleanly to dark dormant sapphire!
    float3 dormantCol = float3(0.010, 0.045, 0.18);
    float3 finalEm = lerp(col * activeBoost, dormantCol * 0.35, spent);

    Emissive = finalEm * ads * EyeInv;
    return lerp(float3(0.04, 0.36, 0.95), float3(0.012, 0.028, 0.075), spent);
    """
    mat = get_or_create_mat(MAT_GAME, "M_M16Astral_Waveguide")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    set_mat_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
    set_mat_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH, True)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -200)
    cam_ts = make_view_ts(mat, -980, -100)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -980, 0)
    p_od = make_scalar(mat, "Overdrive", 0.0, -980, 80)
    p_chg = make_scalar(mat, "ChargeAlpha", 0.0, -980, 160)
    p_flk = make_scalar(mat, "ChargeFlicker", 0.0, -980, 240)
    p_spt = make_scalar(mat, "CoreSpent", 0.0, -980, 320)
    p_ads = make_scalar(mat, "AdsDim", 1.0, -980, 400)
    eye = make_eye_inv(mat, -760, 500, 0.45, 1.55)

    custom = make_custom(
        mat, "M16Astral_Waveguide_Fresnel_V2", hlsl,
        [
            ("UV0", uv0, ""), ("ViewTS", cam_ts, ""), ("Time", t_node, ""),
            ("Overdrive", p_od, ""), ("ChargeAlpha", p_chg, ""),
            ("ChargeFlicker", p_flk, ""), ("CoreSpent", p_spt, ""), ("AdsDim", p_ads, ""),
            ("EyeInv", eye, ""),
        ],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        extra_outputs=[("Emissive", u.CustomMaterialOutputType.CMOT_FLOAT3)],
        x=-420, y=40,
    )

    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, 100)
    c_met.set_editor_property("r", 0.20)
    c_rgh = L.create_material_expression(mat, u.MaterialExpressionConstant, -120, 160)
    c_rgh.set_editor_property("r", 0.08)

    L.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralRev", REV_TAG)
    persist(mat)
    u.log("UPGRADED_MAT: M_M16Astral_Waveguide (+ChargeAlpha/ChargeFlicker/CoreSpent/AdsDim)")
    return mat


def upgrade_spintrail_material() -> u.Material:
    """Upgrade M_M16Astral_SpinTrail:
      Existing: Overdrive (0.0)
      Added:    ChargeAlpha (0.0), ChargeFlicker (0.0), CoreSpent (0.0), AdsDim (1.0)"""
    hlsl = """
    float3 V = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float ndv = saturate(abs(V.z));
    float od    = saturate(Overdrive);
    float chg   = saturate(ChargeAlpha);
    float flk   = saturate(ChargeFlicker);
    float spent = saturate(CoreSpent);
    float ads   = clamp(AdsDim, 0.22, 1.0);

    float3 cEdge = float3(0.03, 0.44, 1.00);
    float3 cCore = float3(0.68, 0.96, 1.00);
    float3 cPeak = float3(0.92, 0.99, 1.00);

    float3 col = lerp(cEdge, cCore, pow(ndv, 1.1));
    col = lerp(col, cPeak, saturate(pow(chg, 1.3) * 0.55 + flk * 0.45));

    float shimmer = 0.88 + 0.12 * sin(Time * (11.0 + chg * 28.0) + UV0.x * 12.0);
    float strobe  = 1.0 + flk * (0.45 + 0.55 * sin(Time * 64.0 + UV0.x * 16.0));
    float alive   = 1.0 - spent;

    return col * ((3.8 + od * 5.2 + chg * 7.5) * shimmer * strobe * alive * ads * EyeInv);
    """
    mat = get_or_create_mat(MAT_GAME, "M_M16Astral_SpinTrail")
    configure_vfx_additive_unlit(mat, two_sided=True)
    mat.set_editor_property("used_with_skeletal_mesh", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -200)
    cam_ts = make_view_ts(mat, -980, -100)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -980, 0)
    p_od = make_scalar(mat, "Overdrive", 0.0, -980, 80)
    p_chg = make_scalar(mat, "ChargeAlpha", 0.0, -980, 160)
    p_flk = make_scalar(mat, "ChargeFlicker", 0.0, -980, 240)
    p_spt = make_scalar(mat, "CoreSpent", 0.0, -980, 320)
    p_ads = make_scalar(mat, "AdsDim", 1.0, -980, 400)
    eye = make_eye_inv(mat, -760, 500, 0.45, 1.55)

    custom = make_custom(
        mat, "M16Astral_SpinTrail_Additive_V2", hlsl,
        [
            ("UV0", uv0, ""), ("ViewTS", cam_ts, ""), ("Time", t_node, ""),
            ("Overdrive", p_od, ""), ("ChargeAlpha", p_chg, ""),
            ("ChargeFlicker", p_flk, ""), ("CoreSpent", p_spt, ""), ("AdsDim", p_ads, ""),
            ("EyeInv", eye, ""),
        ],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        x=-420, y=40,
    )
    L.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralRev", REV_TAG)
    persist(mat)
    u.log("UPGRADED_MAT: M_M16Astral_SpinTrail (+ChargeAlpha/ChargeFlicker/CoreSpent/AdsDim)")
    return mat


def upgrade_steel_master_material() -> u.Material:
    """Upgrade M_M16Astral_SteelMaster (100% native TextureSampleParameter2D ONLY -> HWRT/SM6 0 errors!):
      Adds BarrelChargeGlow (default 0.0) & ChargeFlicker (default 0.0) driving subtle cyan-blue
      ionized edge/seam sheen ONLY when BarrelChargeGlow > 0 (idle output 100% identical to V4!)."""
    bc_tex = u.load_asset(f"{TEX_GAME}/T_M16Astral_Chassis_BC")
    orm_tex = u.load_asset(f"{TEX_GAME}/T_M16Astral_Chassis_ORM")
    n_tex = u.load_asset(f"{TEX_GAME}/T_M16Astral_Chassis_N")
    if not (bc_tex and orm_tex and n_tex):
        raise RuntimeError(f"Missing baseline Chassis 4K textures in {TEX_GAME}!")

    hlsl = """
    float3 bc  = SampleBC;
    float3 orm = SampleORM;
    float3 nBl = SampleN;

    float bvhAO   = lerp(0.62, 1.0, saturate(VtxAO));
    float finalAO = clamp(lerp(0.24, 1.0, orm.r * bvhAO), 0.20, 1.0);
    float met     = saturate(orm.b * MetallicScale);
    float rghBase = clamp(orm.g * RoughnessScale, 0.11, 0.90);
    float rgh     = lerp(rghBase, 0.09, saturate(WeaponWetness) * 0.72);

    // Subtle resin clearcoat ONLY on Chassis (CoatStrength=0 on Barrel keeps bare cold-milled steel razor crisp!)
    float ccMask = saturate((0.55 - rghBase) * 2.4) * (1.0 - met * 0.65);
    CoatOut = clamp(CoatStrength * ccMask + saturate(WeaponWetness) * 0.45, 0.0, 0.65);

    // Ionized cyan-blue edge/seam sheen ONLY when BarrelChargeGlow > 0 (idle = exact zero!)
    float bcg = saturate(BarrelChargeGlow);
    if (bcg > 0.0005)
    {
        float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
        float fres = pow(1.0 - saturate(abs(vTS.z)), 2.55);
        float seamMask = saturate((1.0 - orm.r) * 1.45);
        float pulse = 0.84 + 0.16 * sin(Time * 14.0 - UV0.x * 12.0);
        float flkBoost = 1.0 + saturate(ChargeFlicker) * (0.45 + 0.55 * sin(Time * 58.0 + UV0.y * 10.0));
        float3 ionCol = lerp(float3(0.03, 0.42, 1.00), float3(0.55, 0.94, 1.00), saturate(fres * 0.7 + saturate(ChargeFlicker) * 0.4));
        EmissiveOut = ionCol * (fres * 0.85 + seamMask * 0.65) * bcg * pulse * flkBoost * 1.65 * EyeInv;
    }
    else
    {
        EmissiveOut = float3(0.0, 0.0, 0.0);
    }

    float3 col = saturate(bc * lerp(0.56, 1.02, finalAO));
    Metallic = met;
    AO = finalAO;
    NormalTS = normalize(float3(nBl.xy * NormalStrength, max(0.32, nBl.z)));
    return float4(col, rgh);
    """

    mat = get_or_create_mat(MAT_GAME, "M_M16Astral_SteelMaster")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("tangent_space_normal", True)
    set_mat_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH, True)
    set_mat_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH, True)

    attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 360, 0)
    if not L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError("Failed MP_MATERIAL_ATTRIBUTES on M_M16Astral_SteelMaster")

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1200, 120)
    uv0.set_editor_property("coordinate_index", 0)
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -960, -60)
    cam_ts = make_view_ts(mat, -960, -200)
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -960, -300)
    eye = make_eye_inv(mat, -760, 620, 0.45, 1.55)

    s_bc = make_tex_sample_p(mat, "TexBC", bc_tex, uv0, "", -900, 100, u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = make_tex_sample_p(mat, "TexORM", orm_tex, uv0, "", -900, 260, u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_n = make_tex_sample_p(mat, "TexN", n_tex, uv0, "", -900, 420, u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    inputs_cfg = [
        ("UV0", uv0, ""),
        ("ViewTS", cam_ts, ""),
        ("Time", t_node, ""),
        ("VtxAO", vcol, "R"),
        ("SampleBC", s_bc, "RGB"),
        ("SampleORM", s_orm, "RGB"),
        ("SampleN", s_n, "RGB"),
        ("NormalStrength", make_scalar(mat, "NormalStrength", 0.90, -640, -180), ""),
        ("MetallicScale", make_scalar(mat, "MetallicScale", 1.0, -640, -110), ""),
        ("RoughnessScale", make_scalar(mat, "RoughnessScale", 1.0, -640, -40), ""),
        ("CoatStrength", make_scalar(mat, "CoatStrength", 0.06, -640, 30), ""),
        ("WeaponWetness", make_scalar(mat, "WeaponWetness", 0.0, -640, 100), ""),
        ("BarrelChargeGlow", make_scalar(mat, "BarrelChargeGlow", 0.0, -640, 170), ""),
        ("ChargeFlicker", make_scalar(mat, "ChargeFlicker", 0.0, -640, 240), ""),
        ("EyeInv", eye, ""),
    ]

    custom = make_custom(
        mat, "M16Astral_SteelMaster_PBR_V2", hlsl,
        inputs_cfg,
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
        extra_outputs=[
            ("Metallic", u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("AO", u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("NormalTS", u.CustomMaterialOutputType.CMOT_FLOAT3),
            ("CoatOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
            ("EmissiveOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ],
        x=-280, y=40,
    )

    mask_rgb = L.create_material_expression(mat, u.MaterialExpressionComponentMask, 60, -120)
    mask_rgb.set_editor_property("r", True)
    mask_rgb.set_editor_property("g", True)
    mask_rgb.set_editor_property("b", True)
    mask_rgb.set_editor_property("a", False)
    wire(custom, "", mask_rgb, "")
    wire(mask_rgb, "", attrs, "BaseColor")

    mask_a = L.create_material_expression(mat, u.MaterialExpressionComponentMask, 60, 0)
    mask_a.set_editor_property("r", False)
    mask_a.set_editor_property("g", False)
    mask_a.set_editor_property("b", False)
    mask_a.set_editor_property("a", True)
    wire(custom, "", mask_a, "")
    wire(mask_a, "", attrs, "Roughness")

    wire(custom, "Metallic", attrs, "Metallic")
    wire(custom, "AO", attrs, "AmbientOcclusion")
    wire(custom, "NormalTS", attrs, "Normal")
    wire_any(custom, "CoatOut", attrs, ("ClearCoat", "CustomData0"))
    wire(custom, "EmissiveOut", attrs, "EmissiveColor")

    c_ccr = L.create_material_expression(mat, u.MaterialExpressionConstant, 120, 260)
    c_ccr.set_editor_property("r", 0.16)
    wire_any(c_ccr, "", attrs, ("ClearCoatRoughness", "CustomData1"))

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralRev", REV_TAG)
    persist(mat)

    # Refresh MI_M16Astral_Chassis & MI_M16Astral_Barrel so they cleanly pick up the upgraded parent
    for mi_name in ("MI_M16Astral_Chassis", "MI_M16Astral_Barrel"):
        mi_pkg = f"{MAT_GAME}/{mi_name}"
        if E.does_asset_exist(mi_pkg):
            mi = u.load_asset(mi_pkg)
            if isinstance(mi, u.MaterialInstanceConstant):
                L.update_material_instance(mi)
                persist(mi)
                u.log(f"REFRESHED_MI: {mi_pkg}")

    u.log("UPGRADED_MAT: M_M16Astral_SteelMaster (+BarrelChargeGlow/ChargeFlicker, native TextureSampleParameter2D only)")
    return mat


# ─────────────────────────────────────────────────────────────────────────────
# 5. Import All 16 Cosmic-Energy WAV Masters + ATT_M16Astral_Plasma_3D (3200 cm)
# ─────────────────────────────────────────────────────────────────────────────
def import_audio_suite() -> dict:
    E.make_directory(AUDIO_GAME)

    # Create / update SoundAttenuation ATT_M16Astral_Plasma_3D (radius 3200 cm!)
    att_pkg = f"{AUDIO_GAME}/ATT_M16Astral_Plasma_3D"
    if E.does_asset_exist(att_pkg):
        att = u.load_asset(att_pkg)
    else:
        att = A.create_asset("ATT_M16Astral_Plasma_3D", AUDIO_GAME, u.SoundAttenuation, u.SoundAttenuationFactory())
    st = att.get_editor_property("attenuation")
    st.set_editor_property("attenuate", True)
    st.set_editor_property("spatialize", True)
    st.set_editor_property("distance_algorithm", u.AttenuationDistanceModel.NATURAL_SOUND)
    st.set_editor_property("attenuation_shape", u.AttenuationShape.SPHERE)
    st.set_editor_property("attenuation_shape_extents", u.Vector(240.0, 0.0, 0.0))
    st.set_editor_property("falloff_distance", 3200.0)
    att.set_editor_property("attenuation", st)
    persist(att)
    u.log(f"BUILT_ATTENUATION: {att_pkg} (inner=240cm, falloff=3200cm)")

    # Create / update SoundConcurrency CON_M16Astral_Plasma for clean multiplayer mix hygiene
    con_pkg = f"{AUDIO_GAME}/CON_M16Astral_Plasma"
    if E.does_asset_exist(con_pkg):
        con = u.load_asset(con_pkg)
    else:
        con = A.create_asset("CON_M16Astral_Plasma", AUDIO_GAME, u.SoundConcurrency, u.SoundConcurrencyFactory())
    cst = con.get_editor_property("concurrency")
    cst.set_editor_property("max_count", 6)
    cst.set_editor_property("limit_to_owner", False)
    cst.set_editor_property("resolution_rule", u.MaxConcurrentResolutionRule.STOP_OLDEST)
    con.set_editor_property("concurrency", cst)
    persist(con)

    base_names = [
        "SW_M16Astral_Charge_Start",
        "SW_M16Astral_Charge_Mid",
        "SW_M16Astral_Charge_End",
        "SW_M16Astral_DischargeFire",
        "SW_M16Astral_PlasmaBlast",
        "SW_M16Astral_CoreEject",
        "SW_M16Astral_CoreInsert",
        "SW_M16Astral_CoreIgnite",
    ]
    wav_names = []
    for bn in base_names:
        wav_names.append((bn, False))
        wav_names.append((f"{bn}_3D", True))

    imported = {}
    for nm, is_3d in wav_names:
        src = AUDIO_SRC / f"{nm}.wav"
        if not src.exists():
            raise FileNotFoundError(f"Missing audio master WAV: {src}")
        pkg = f"{AUDIO_GAME}/{nm}"

        # Clean replace prevents UE silent-skip reimport edge cases
        if E.does_asset_exist(pkg):
            E.delete_asset(pkg)

        task = u.AssetImportTask()
        task.filename = str(src)
        task.destination_path = AUDIO_GAME
        task.destination_name = nm
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        A.import_asset_tasks([task])

        sw = u.load_asset(pkg)
        if not isinstance(sw, u.SoundWave):
            raise RuntimeError(f"Failed importing SoundWave {pkg}")

        sw.set_editor_property("looping", False)
        sw.set_editor_property("volume", 1.0)
        sw.set_editor_property("compression_quality", 90)
        sw.set_editor_property("loading_behavior", u.SoundWaveLoadingBehavior.FORCE_INLINE)
        if is_3d:
            sw.set_editor_property("attenuation_settings", att)
            try:
                sw.set_editor_property("override_concurrency", False)
                sw.set_editor_property("concurrency_set", {con})
            except Exception as ex:
                u.log_warning(f"concurrency note on {nm}: {ex}")

        E.set_metadata_tag(sw, "M16AstralAudioSHA", sha256_of(src))
        persist(sw)
        dur_s = float(sw.get_editor_property("duration")) if hasattr(sw, "get_editor_property") else 0.0
        imported[nm] = {"asset_path": sw.get_path_name(), "is_3d": is_3d, "duration_s": round(dur_s, 4)}
        u.log(f"IMPORTED_AUDIO: {pkg} (3D={is_3d}, dur={dur_s:.3f}s)")

    return {
        "attenuation": att.get_path_name(),
        "concurrency": con.get_path_name(),
        "sounds": imported,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 6. Optional Core Swap AnimSequence Import (120Hz + BC_M4Viewmodel)
# ─────────────────────────────────────────────────────────────────────────────
def import_core_swap_anim_if_present() -> dict | None:
    if not CORE_SWAP_ANIM_FBX.exists():
        u.log(f"CORE_SWAP_ANIM_FBX not present yet (skipping cleanly): {CORE_SWAP_ANIM_FBX}")
        return None

    skel = u.load_asset(M16_SKEL_PATH)
    if not skel:
        raise RuntimeError(f"Missing skeleton {M16_SKEL_PATH}")
    bc = u.load_asset(BC_M4_VIEWMODEL_PATH)
    if not bc:
        raise RuntimeError(f"Missing bone compression settings {BC_M4_VIEWMODEL_PATH}")

    E.make_directory(ANIM_GAME)
    anim_name = "A_M16_Astral_CoreSwap"
    pkg = f"{ANIM_GAME}/{anim_name}"

    flag = "Interchange.FeatureFlags.Import.FBX"
    prev_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        opts.import_as_skeletal = False
        opts.import_mesh = False
        opts.import_animations = True
        opts.import_materials = False
        opts.import_textures = False
        opts.create_physics_asset = False
        opts.skeleton = skel
        opts.anim_sequence_import_data.set_editor_property("use_default_sample_rate", False)
        opts.anim_sequence_import_data.set_editor_property("custom_sample_rate", 120)

        task = u.AssetImportTask()
        task.filename = str(CORE_SWAP_ANIM_FBX)
        task.destination_path = ANIM_GAME
        task.destination_name = anim_name
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.options = opts
        task.factory = u.FbxFactory()
        A.import_asset_tasks([task])
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")

    anim = u.load_asset(pkg)
    if not isinstance(anim, u.AnimSequence):
        raise RuntimeError(f"Failed importing AnimSequence {pkg}")
    anim.set_editor_property("bone_compression_settings", bc)
    E.set_metadata_tag(anim, "M16AstralAnimSHA", sha256_of(CORE_SWAP_ANIM_FBX))
    persist(anim)
    info = {
        "asset_path": anim.get_path_name(),
        "skeleton": skel.get_path_name(),
        "duration_s": round(float(anim.get_play_length()), 4),
        "sample_rate": 120,
        "bone_compression": bc.get_path_name(),
    }
    u.log(f"IMPORTED_CORE_SWAP_ANIM: {info}")
    return info


# ─────────────────────────────────────────────────────────────────────────────
# Main Entrypoint
# ─────────────────────────────────────────────────────────────────────────────
def main():
    if "--anim-only" in sys.argv:
        anim_info = import_core_swap_anim_if_present()
        u.log("STEP8B_ANIM_ONLY_COMPLETE: " + json.dumps(anim_info, ensure_ascii=False))
        return

    # 1. Import all 3x 2K VFX Textures (Noise + Crater/Fracture Sigil + Pyroclastic Cloud/Heat Map)
    tex_noise = import_vfx_texture(VFX_TEX_SRC / "T_M16Astral_PlasmaNoise_2K.png", "T_M16Astral_PlasmaNoise_2K", clamped=False)
    tex_sigil = import_vfx_texture(VFX_TEX_SRC / "T_M16Astral_BlastSigil_2K.png", "T_M16Astral_BlastSigil_2K", clamped=True)
    tex_pyro  = import_vfx_texture(VFX_TEX_SRC / "T_M16Astral_PlasmaPyro_2K.png",  "T_M16Astral_PlasmaPyro_2K",  clamped=False)

    # 2. Import all 8 VFX StaticMeshes (Non-Nanite, zero collision)
    vfx_mesh_names = [
        "SM_M16Astral_PlasmaBeam",
        "SM_M16Astral_MuzzleCharge",
        "SM_M16Astral_BlastCore",
        "SM_M16Astral_BlastDome",
        "SM_M16Astral_BlastRing",
        "SM_M16Astral_BlastArcs",
        "SM_M16Astral_BlastScorch",
        "SM_M16Astral_CoreVentPlume",
    ]
    vfx_meshes = {}
    for nm in vfx_mesh_names:
        vfx_meshes[nm] = import_clean_static_mesh(VFX_MESH_SRC / f"{nm}.fbx", VFX_MESH_GAME, nm)

    # 3. Build all 8 SM6+HWRT Zero-Error V2 VFX Materials and bind each VFX StaticMesh slot 0!
    vfx_mat_map = {
        "SM_M16Astral_PlasmaBeam":    build_vfx_plasma_beam_mat(tex_noise),
        "SM_M16Astral_MuzzleCharge":  build_vfx_muzzle_charge_mat(tex_noise),
        "SM_M16Astral_BlastCore":     build_vfx_blast_core_mat(tex_noise, tex_pyro),
        "SM_M16Astral_BlastDome":     build_vfx_blast_dome_mat(tex_noise, tex_pyro),
        "SM_M16Astral_BlastRing":     build_vfx_blast_ring_mat(tex_noise, tex_sigil),
        "SM_M16Astral_BlastArcs":     build_vfx_blast_arcs_mat(tex_noise),
        "SM_M16Astral_BlastScorch":   build_vfx_blast_scorch_mat(tex_sigil, tex_noise),
        "SM_M16Astral_CoreVentPlume": build_vfx_core_vent_plume_mat(tex_noise),
    }
    for sm_name, mat in vfx_mat_map.items():
        sm = vfx_meshes[sm_name]
        for slot_i in range(max(1, len(sm.static_materials))):
            sm.set_material(slot_i, mat)
        persist(sm)

    # 3B. Build 3 Niagara Sprite Materials & 4-Emitter UE 5.8 Niagara System (NS_M16Astral_PlasmaExplosion)
    m_n_smoke  = build_niagara_smoke_mat(tex_pyro, tex_noise)
    m_n_sparks = build_niagara_sparks_mat()
    m_n_shards = build_niagara_shards_mat()
    ns_blast   = build_niagara_plasma_explosion(m_n_smoke, m_n_sparks, m_n_shards)

    # 4. Upgrade all 4 existing weapon materials cleanly (preserving idle V4 beauty!)
    m_starcore = upgrade_starcore_material()
    m_waveguide = upgrade_waveguide_material()
    m_spintrail = upgrade_spintrail_material()
    m_steel = upgrade_steel_master_material()

    # 5. Import SM_M16Astral_OrbCore.fbx into Rings/SM_M16Astral_OrbCore (bound to M_M16Astral_StarCore!)
    orb_core_path = None
    if ORB_CORE_FBX.exists():
        sm_orb = import_clean_static_mesh(ORB_CORE_FBX, RINGS_GAME, "SM_M16Astral_OrbCore")
        sm_sub_orb = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
        if sm_sub_orb:
            lod_opts = u.StaticMeshReductionOptions()
            lod_opts.auto_compute_lod_screen_size = False
            r0 = u.StaticMeshReductionSettings(); r0.percent_triangles = 1.00; r0.screen_size = 1.00
            r1 = u.StaticMeshReductionSettings(); r1.percent_triangles = 0.45; r1.screen_size = 0.25
            r2 = u.StaticMeshReductionSettings(); r2.percent_triangles = 0.18; r2.screen_size = 0.08
            lod_opts.reduction_settings = [r0, r1, r2]
            sm_sub_orb.set_lods(sm_orb, lod_opts)
            sm_sub_orb.remove_collisions(sm_orb)
        for slot_i in range(max(1, len(sm_orb.static_materials))):
            sm_orb.set_material(slot_i, m_starcore)
        persist(sm_orb)
        orb_core_path = sm_orb.get_path_name()
        u.log(f"BOUND_ORB_CORE: {orb_core_path} -> M_M16Astral_StarCore")
    else:
        u.log_warning(f"SM_M16Astral_OrbCore.fbx not found at {ORB_CORE_FBX}")

    # 6. Import all 16 Audio WAVs + ATT_M16Astral_Plasma_3D (3200 cm)
    audio_info = import_audio_suite()

    # 7. Import A_M16_Astral_CoreSwap.fbx if present
    anim_info = import_core_swap_anim_if_present()

    # 8. Write unified receipt JSON
    receipt = {
        "rev": REV_TAG,
        "imported_utc": datetime.now(timezone.utc).isoformat(),
        "hwrt_sm6_zero_custom_sample_verified": True,
        "vfx_textures": {
            "T_M16Astral_PlasmaNoise_2K": tex_noise.get_path_name(),
            "T_M16Astral_BlastSigil_2K": tex_sigil.get_path_name(),
            "T_M16Astral_PlasmaPyro_2K": tex_pyro.get_path_name(),
        },
        "vfx_meshes": {k: v.get_path_name() for k, v in vfx_meshes.items()},
        "vfx_materials": {
            **{m.get_name(): m.get_path_name() for m in vfx_mat_map.values()},
            m_n_smoke.get_name(): m_n_smoke.get_path_name(),
            m_n_sparks.get_name(): m_n_sparks.get_path_name(),
            m_n_shards.get_name(): m_n_shards.get_path_name(),
        },
        "niagara_systems": {
            "NS_M16Astral_PlasmaExplosion": ns_blast.get_path_name(),
        },
        "orb_core_mesh": orb_core_path,
        "upgraded_weapon_materials": {
            "M_M16Astral_StarCore": m_starcore.get_path_name(),
            "M_M16Astral_Waveguide": m_waveguide.get_path_name(),
            "M_M16Astral_SpinTrail": m_spintrail.get_path_name(),
            "M_M16Astral_SteelMaster": m_steel.get_path_name(),
        },
        "audio": audio_info,
        "core_swap_anim": anim_info,
    }
    out_receipt = PROD_DIR / "vfx_audio_anim_import_receipt.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"WROTE_RECEIPT: {out_receipt}")
    u.log("STEP8B_M16ASTRAL_PLASMA_VFX_AUDIO_ANIM_IMPORT_COMPLETE")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        u.log_error(traceback.format_exc())
        raise
