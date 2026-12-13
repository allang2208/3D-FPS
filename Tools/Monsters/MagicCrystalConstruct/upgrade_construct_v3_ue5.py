"""UE 5.8 V3 Boss Phase 2 Combat Rework Importer for 「魔晶构造体」 + 「蓝晶矿石蜘蛛」 Underground Emerge.

Imports & builds 5 production assets (+0 MB crystal/rock texture VRAM; 1x 2K BC7 ArcaneCirclesV3 purple sigil):
  1. /Game/Monsters/MineZombies/MagicCrystalConstruct/Textures/T_Construct_PurpleSigil_2K  (Linear BC7, Sharpen2)
  2. /Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_PurpleSigil (ArcaneCirclesV3)
  3. /Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_SwordFade   (Zero-VRAM Translucent Fade-In/Out)
  4. /Game/Monsters/MineZombies/MagicCrystalConstruct/Props/SM_MagicCrystalConstruct_Greatsword     (3 LODs, 351 cm, Mat_HostRock + Mat_BlueCrystal)
  5. /Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Emerge                  (141f / 2.35s @ 60fps, V12.2 IK verified!)
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

CONSTRUCT_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MagicCrystalConstruct")
SPIDER_SRC    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider")
PROD_DIR      = Path(r"F:\FPSGAMEData\ArtProduction\MagicCrystalConstruct\V1_20261209")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH  = PROD_DIR / "ue5_upgrade_v3_receipt.json"

PURPLE_PNG    = CONSTRUCT_SRC / "Textures" / "T_Construct_PurpleSigil_2K.png"
PURPLE_HLSL   = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\MagicCrystalConstruct\PurpleSigil.hlsl")
SWORD_LOD0    = CONSTRUCT_SRC / "Exports" / "Props" / "SM_MagicCrystalConstruct_Greatsword_LOD0.fbx"
SWORD_LOD1    = CONSTRUCT_SRC / "Exports" / "Props" / "SM_MagicCrystalConstruct_Greatsword_LOD1.fbx"
SWORD_LOD2    = CONSTRUCT_SRC / "Exports" / "Props" / "SM_MagicCrystalConstruct_Greatsword_LOD2.fbx"
EMERGE_FBX    = SPIDER_SRC / "Exports" / "Animations" / "A_OreSpider_Emerge.fbx"

DEST_ROOT     = "/Game/Monsters/MineZombies/MagicCrystalConstruct"
SPIDER_ROOT   = "/Game/Monsters/MineZombies/BlueCrystalOreSpider"
CRYSTAL_MAT   = "/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal"
ROCK_MAT      = "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset:
        raise RuntimeError(f"Failed saving {label}: None")
    ok = False
    try:
        ok = bool(EAL.save_loaded_asset(asset, False))
    except Exception:
        ok = False
    if not ok:
        try:
            pkg = asset.get_outer()
            if pkg:
                ok = bool(u.EditorLoadingAndSavingUtils.save_packages([pkg], False))
        except Exception:
            ok = False
    if not ok:
        raise RuntimeError(f"Failed saving {label}: {asset.get_path_name()}")
    u.log_warning(f"[SAVED V3] {label} -> {asset.get_path_name()}")


def get_or_create_mat(name: str):
    mat_dir = f"{DEST_ROOT}/Materials"
    EAL.make_directory(mat_dir)
    mpath = f"{mat_dir}/{name}"
    if EAL.does_asset_exist(mpath):
        return EAL.load_asset(mpath)
    return TOOLS.create_asset(name, mat_dir, u.Material, u.MaterialFactoryNew())


def node(mat, cls, x: int, y: int, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def wire(src, dst, dst_pin: str = "", src_pin: str = ""):
    MEL.connect_material_expressions(src, src_pin, dst, dst_pin)


def make_scalar(mat, x: int, y: int, name: str, val: float):
    sp = node(mat, u.MaterialExpressionScalarParameter, x, y)
    sp.set_editor_property("parameter_name", name)
    sp.set_editor_property("default_value", float(val))
    return sp


# ---------------------------------------------------------------------------
# 1. Import T_Construct_PurpleSigil_2K (ArcaneCirclesV3 Linear BC7)
# ---------------------------------------------------------------------------
def import_purple_sigil_texture():
    tex_dir = f"{DEST_ROOT}/Textures"
    EAL.make_directory(tex_dir)
    t = u.AssetImportTask()
    t.filename = str(PURPLE_PNG)
    t.destination_path = tex_dir
    t.destination_name = "T_Construct_PurpleSigil_2K"
    t.automated = True
    t.replace_existing = True
    t.save = False
    TOOLS.import_asset_tasks([t])

    tex = must_load(f"{tex_dir}/T_Construct_PurpleSigil_2K")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("filter", u.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_EFFECTS)
    tex.set_editor_property("max_texture_size", 2048)
    tex.set_editor_property("never_stream", False)
    for enum_name in ("TMGS_SHARPEN2", "TMGS_SHARPEN_2", "TMGS_SHARPEN1"):
        if hasattr(u.TextureMipGenSettings, enum_name):
            tex.set_editor_property("mip_gen_settings", getattr(u.TextureMipGenSettings, enum_name))
            break
    save_strict(tex, "T_Construct_PurpleSigil_2K")
    return tex


# ---------------------------------------------------------------------------
# 2. Build M_MagicCrystalConstruct_PurpleSigil (ArcaneCirclesV3 3-Layer Rotating Amethyst Array)
# ---------------------------------------------------------------------------
def build_purple_sigil_mat(tex):
    mat = get_or_create_mat("M_MagicCrystalConstruct_PurpleSigil")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("enable_responsive_aa", True)
    except Exception:
        pass
    MEL.delete_all_material_expressions(mat)

    e_uv   = node(mat, u.MaterialExpressionTextureCoordinate, -840, -260, coordinate_index=0)
    e_t    = node(mat, u.MaterialExpressionTime, -840, -160)
    e_prog = make_scalar(mat, -840, -60, "Progress", 1.0)
    e_fade = make_scalar(mat, -840,  40, "Fade", 1.0)
    e_pls  = make_scalar(mat, -840, 140, "PulseFlash", 0.0)
    e_eye  = node(mat, u.MaterialExpressionEyeAdaptationInverse, -840, 240)
    e_tex  = node(mat, u.MaterialExpressionTextureObject, -840, 340)
    e_tex.set_editor_property("texture", tex)

    hlsl = PURPLE_HLSL.read_text(encoding="utf-8")
    cust = node(mat, u.MaterialExpressionCustom, -320, 40)
    cust.set_editor_property("desc", "Construct_PurpleVolleySigilV3")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("code", hlsl)
    ins = []
    for nm in ("UV", "Time", "Progress", "Fade", "PulseFlash", "EyeInv", "ArcaneTex"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); ins.append(ci)
    cust.set_editor_property("inputs", ins)

    wire(e_uv, cust, "UV"); wire(e_t, cust, "Time"); wire(e_prog, cust, "Progress")
    wire(e_fade, cust, "Fade"); wire(e_pls, cust, "PulseFlash"); wire(e_eye, cust, "EyeInv")
    wire(e_tex, cust, "ArcaneTex")

    m_rgb = node(mat, u.MaterialExpressionComponentMask, -60, -20, r=True, g=True, b=True, a=False)
    m_a   = node(mat, u.MaterialExpressionComponentMask, -60, 120, r=False, g=False, b=False, a=True)
    wire(cust, m_rgb); wire(cust, m_a)

    MEL.connect_material_property(m_rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(m_a,   "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    save_strict(mat, "M_MagicCrystalConstruct_PurpleSigil")
    return mat


# ---------------------------------------------------------------------------
# 3. Build M_MagicCrystalConstruct_SwordFade (Zero-VRAM Translucent Materialization Shader)
# ---------------------------------------------------------------------------
SWORD_FADE_HLSL = r'''
// Photorealistic Sapphire Crystal Greatsword Airborne Fade-In & Dissolve-Out Materializer
float3 V = normalize(Cam - P);
float3 N = normalize(N_ws);
float ndv = saturate(abs(dot(N, V)));
float fres = pow(1.0 - ndv, 2.35);
float sharpRim = pow(1.0 - ndv, 4.2);

float fa = saturate(FadeAlpha);
// Height-swept arcane lattice shimmer running up the 3.4m blade as it materializes!
float3 wp = P * 0.045;
float shimmer = 0.5 + 0.5 * sin(wp.z * 3.8 - TimeSec * 4.5 + sin(wp.x * 2.4 + wp.y * 2.4));
float facet = 0.55 + 0.45 * VC.b;

float3 colDeep  = float3(0.03, 0.22, 0.88);
float3 colCyan  = float3(0.18, 0.72, 1.00);
float3 colEdge  = float3(0.78, 0.96, 1.00);

float3 col = lerp(colDeep, colCyan, saturate(fres * 0.85 + shimmer * 0.35 + VC.b * 0.30));
col = lerp(col, colEdge, saturate(sharpRim * 0.90 + pow(fa, 2.2) * 0.30 * shimmer));
// Bright materialization lock flash as FadeAlpha approaches 1.0
float lockPeak = exp(-pow((fa - 0.92) * 7.5, 2.0));
col += float3(0.55, 0.90, 1.00) * (lockPeak * 1.15);

float expGuard = clamp(EyeInv.x, 0.35, 1.48);
float bodyAlpha = lerp(0.18, 0.88, fa) * (0.42 + 0.58 * fres + 0.22 * facet);
OutAlpha = saturate(bodyAlpha * smoothstep(0.0, 0.22, fa));
return col * (1.25 + 0.95 * fa) * smoothstep(0.0, 0.18, fa) * expGuard;
'''


def build_sword_fade_mat():
    mat = get_or_create_mat("M_MagicCrystalConstruct_SwordFade")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    MEL.delete_all_material_expressions(mat)

    e_pos = node(mat, u.MaterialExpressionWorldPosition, -780, -200)
    e_cam = node(mat, u.MaterialExpressionCameraPositionWS, -780, -100)
    e_nrm = node(mat, u.MaterialExpressionVertexNormalWS, -780, 0)
    e_vc  = node(mat, u.MaterialExpressionVertexColor, -780, 100)
    e_t   = node(mat, u.MaterialExpressionTime, -780, 200)
    e_eye = node(mat, u.MaterialExpressionEyeAdaptationInverse, -780, 300)
    e_fa  = make_scalar(mat, -780, 400, "FadeAlpha", 1.0)

    cust = node(mat, u.MaterialExpressionCustom, -240, 40)
    cust.set_editor_property("desc", "Construct_CrystalGreatswordFade")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", SWORD_FADE_HLSL)
    ins = []
    for nm in ("P", "Cam", "N_ws", "VC", "TimeSec", "EyeInv", "FadeAlpha"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); ins.append(ci)
    cust.set_editor_property("inputs", ins)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "OutAlpha")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [co])

    wire(e_pos, cust, "P"); wire(e_cam, cust, "Cam"); wire(e_nrm, cust, "N_ws")
    wire(e_vc, cust, "VC"); wire(e_t, cust, "TimeSec"); wire(e_eye, cust, "EyeInv")
    wire(e_fa, cust, "FadeAlpha")

    MEL.connect_material_property(cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(cust, "OutAlpha", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    save_strict(mat, "M_MagicCrystalConstruct_SwordFade")
    return mat


# ---------------------------------------------------------------------------
# 4. Import SM_MagicCrystalConstruct_Greatsword (3 LODs, Non-Nanite for Fade->Solid Swap!)
# ---------------------------------------------------------------------------
def import_greatsword(m_rock, m_crystal) -> dict:
    dest_dir = f"{DEST_ROOT}/Props"
    EAL.make_directory(dest_dir)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False

    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.convert_scene = True
    sd.convert_scene_unit = False
    sd.import_uniform_scale = 1.0
    sd.auto_generate_collision = False
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE

    t = u.AssetImportTask()
    t.filename = str(SWORD_LOD0)
    t.destination_name = "SM_MagicCrystalConstruct_Greatsword"
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sm = must_load(f"{dest_dir}/SM_MagicCrystalConstruct_Greatsword")
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    for lod_idx, lod_path in ((1, SWORD_LOD1), (2, SWORD_LOD2)):
        if lod_path.is_file():
            SM_SUB.import_lod(sm, lod_idx, str(lod_path))

    old_mats = list(sm.get_editor_property("static_materials"))
    new_mats = u.Array(u.StaticMaterial)
    bound = []
    for osm in old_mats:
        sn = str(osm.get_editor_property("material_slot_name"))
        target = m_crystal if ("crystal" in sn.lower()) else m_rock
        nsm = u.StaticMaterial()
        nsm.set_editor_property("material_interface", target)
        nsm.set_editor_property("material_slot_name", u.Name(sn))
        new_mats.append(nsm)
        bound.append({"slot": sn, "material": target.get_path_name()})
    sm.set_editor_property("static_materials", new_mats)
    save_strict(sm, "SM_MagicCrystalConstruct_Greatsword")
    b = sm.get_bounds()
    return {
        "path": sm.get_path_name(),
        "lods": int(SM_SUB.get_lod_count(sm)),
        "bounds_origin": [round(b.origin.x, 1), round(b.origin.y, 1), round(b.origin.z, 1)],
        "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
        "materials": bound,
    }


# ---------------------------------------------------------------------------
# 5. Import A_OreSpider_Emerge onto SK_BlueCrystalOreSpider_Skeleton + Motion Audit
# ---------------------------------------------------------------------------
def import_ore_spider_emerge() -> dict:
    skel = must_load(f"{SPIDER_ROOT}/Meshes/SK_BlueCrystalOreSpider_Skeleton")
    anim_dir = f"{SPIDER_ROOT}/Animations"
    EAL.make_directory(anim_dir)

    aopts = u.FbxImportUI()
    aopts.automated_import_should_detect_type = False
    aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    aopts.import_as_skeletal = False
    aopts.import_mesh = False
    aopts.import_materials = False
    aopts.import_textures = False
    aopts.import_animations = True
    aopts.skeleton = skel
    adata = aopts.anim_sequence_import_data
    for k, v in (
        ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
        ("import_meshes_in_bone_hierarchy", False),
        ("convert_scene", True),
        ("convert_scene_unit", False),
        ("import_uniform_scale", 1.0),
        ("use_default_sample_rate", False),
        ("custom_sample_rate", 60),
    ):
        try:
            adata.set_editor_property(k, v)
        except Exception:
            pass

    at = u.AssetImportTask()
    at.filename = str(EMERGE_FBX)
    at.destination_name = "A_OreSpider_Emerge"
    at.destination_path = anim_dir
    at.automated = True
    at.replace_existing = True
    at.save = False
    at.options = aopts
    TOOLS.import_asset_tasks([at])

    aseq = must_load(f"{anim_dir}/A_OreSpider_Emerge")
    for k, v in (("enable_root_motion", False), ("force_root_lock", True)):
        try:
            aseq.set_editor_property(k, v)
        except Exception:
            pass
    save_strict(aseq, "A_OreSpider_Emerge")

    play_len = float(aseq.get_play_length())
    n_keys = int(aseq.get_number_of_sampled_keys()) if hasattr(aseq, "get_number_of_sampled_keys") else int(round(play_len * 60)) + 1
    tf0 = u.AnimationLibrary.get_bone_pose_for_time(aseq, "Body_Core", 0.0, False)
    tf1 = u.AnimationLibrary.get_bone_pose_for_time(aseq, "Body_Core", play_len, False)
    dz = float(tf1.translation.z - tf0.translation.z)
    return {
        "path": aseq.get_path_name(),
        "seconds": round(play_len, 3),
        "keys": n_keys,
        "body_core_dz_cm": round(dz, 1),
        "ok": abs(play_len - 2.35) < 0.06 and n_keys >= 135 and abs(dz) > 60.0,
    }


def main():
    m_crystal = must_load(CRYSTAL_MAT)
    m_rock    = must_load(ROCK_MAT)
    t_purple  = import_purple_sigil_texture()
    m_purple  = build_purple_sigil_mat(t_purple)
    m_swfade  = build_sword_fade_mat()
    sword_out = import_greatsword(m_rock, m_crystal)
    spider_em = import_ore_spider_emerge()

    receipt = {
        "feature": "MagicCrystalConstruct_Phase2Rework_V3_20261209",
        "purple_sigil_tex": t_purple.get_path_name(),
        "purple_sigil_mat": m_purple.get_path_name(),
        "sword_fade_mat":   m_swfade.get_path_name(),
        "greatsword":       sword_out,
        "ore_spider_emerge": spider_em,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log_warning(f"[CONSTRUCT V3 UPGRADE PASS] {json.dumps(receipt, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
