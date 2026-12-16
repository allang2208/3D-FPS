"""Step 13b: UE 5.8 Headless Importer for RootseerLord V7 Pure Floating Eyeball & Sculpted Dark-Walnut Roots.

Imports into AlwaysCook `/Game/Monsters/RootseerLord/`:
  - 2K exact-transferred SummonEye PBR (`T_RootseerLord_SummonEye_{BC,ORM,N,EmissiveMask}`)
  - 2K dark-walnut bark + crevice mycelium PBR (`T_RootseerLord_RootWood_{BC,ORM,N,EmissiveMask}`)
  - `M_RootseerLord_SummonEye` (SM6 DefaultLit Masked, exact M_RootseerLord_PBR eye/mycelium radiance + dissolve)
  - `M_RootseerLord_RootWood`  (SM6 DefaultLit Opaque ISM-enabled, 20-ray BVH VertexColor AO + 1:1 dark-walnut calibration)
  - `SM_RootseerLord_{SummonEye,AnchoredRoots,EntangleRoot,RootCage}` (3 Non-Nanite LODs each, REPLACE VertexColors)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_DIR      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord")
TEX_DIR      = SRC_DIR / "Textures"
EXP_EYE_DIR  = SRC_DIR / "Exports" / "SummonEye"
EXP_P2_DIR   = SRC_DIR / "Exports" / "Phase2Roots"
BATCH_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/RootseerLord/V7_PureEyeAndSculptedRoots")
BATCH_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = BATCH_DIR / "v7_ue5_import_receipt.json"

DST_TEX  = "/Game/Monsters/RootseerLord/Textures"
DST_MAT  = "/Game/Monsters/RootseerLord/Materials"
DST_MESH = "/Game/Monsters/RootseerLord/Meshes"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

SUMMON_EYE_V7_EMISSIVE_HLSL = r'''
float eyeMask = saturate(MaskRGB.r);
float mycMask = saturate(MaskRGB.g);
float nVal    = saturate(MaskRGB.b);

float mAlpha   = saturate(MaterializeAlpha);
float thresh   = 1.0 - mAlpha;
float edgeDist = nVal - thresh;
float rimMask  = smoothstep(-0.02, 0.04, edgeDist) * (1.0 - smoothstep(0.05, 0.16, edgeDist))
               * smoothstep(0.01, 0.08, mAlpha) * (1.0 - smoothstep(0.92, 0.995, mAlpha));
float earlyGlow = (1.0 - smoothstep(0.25, 0.95, mAlpha)) * 0.42;

// Exact M_RootseerLord_PBR ocular glow + ChargeViolet shift during secondary laser!
float irisLum = saturate(dot(BaseCol, float3(0.36, 0.44, 0.20)) * 2.35);
float eyeBreath = 0.90 + 0.10 * sin(TimeVal * 2.6);
float3 eyeDeepIdle = float3(0.76, 0.04, 0.14);
float3 eyeHotIdle  = float3(1.22, 0.34, 0.42);
float3 eyeDeepChg  = float3(0.72, 0.08, 1.48);
float3 eyeHotChg   = float3(1.42, 0.36, 2.65);
float chg = saturate(ChargeViolet);
float3 eyeDeep = lerp(eyeDeepIdle, eyeDeepChg, chg);
float3 eyeHot  = lerp(eyeHotIdle,  eyeHotChg,  chg);
float3 eyeCol  = lerp(eyeDeep, eyeHot, pow(irisLum, 0.85)) * (0.14 + 1.05 * irisLum);
float3 eyeGlow = eyeCol * (eyeMask * max(0.0, EyeGlowIntensity) * eyeBreath);

float mycWave  = 0.86 + 0.14 * sin(TimeVal * 1.9 + 0.9);
float mycLum   = saturate(dot(BaseCol, float3(0.24, 0.30, 0.46)) * 2.0);
float3 mycCol  = lerp(float3(0.36, 0.20, 0.82), float3(0.72, 0.56, 1.05), mycLum);
float3 mycGlow = mycCol * (mycMask * max(0.0, MyceliumPulse) * mycWave * (0.45 + 0.65 * mycLum));

float3 rimCol = float3(2.25, 0.45, 4.10);
float3 hitCol = float3(2.90, 1.95, 3.80);

float3 em = eyeGlow + mycGlow
          + rimCol * (rimMask * 1.60 + earlyGlow * 0.36)
          + hitCol * saturate(HitFlash);

float expGuard = clamp(EyeInv.x, 0.32, 2.05);
return em * expGuard;
'''

SUMMON_EYE_V7_MASK_HLSL = r'''
float mAlpha = saturate(MaterializeAlpha);
if (mAlpha >= 0.995) return 1.0;
if (mAlpha <= 0.005) return 0.0;
float nVal = saturate(MaskRGB.b);
float micro = frac(sin(dot(floor(ScreenPos.xy * 1024.0), float2(12.9898, 78.233))) * 43758.5453);
float combined = lerp(nVal, micro, 0.22);
return saturate((combined - (1.0 - mAlpha)) * 6.0 + 0.5);
'''

ROOT_WOOD_V7_BASECOLOR_HLSL = r'''
// Apply baked 20-ray Blender BVHTree Vertex AO into deep root-fork hollows & ground folds!
float bvhAO = clamp(VC.r, 0.24, 1.0);
return BaseCol * lerp(0.46, 1.06, bvhAO);
'''

ROOT_WOOD_V7_EMISSIVE_HLSL = r'''
// Exact M_RootseerLord_PBR delicate pale-lavender mycelium emission (crevices + slender 3D climbing threads only!)
float mycMask = saturate(MaskRGB.g);
float mycWave = 0.86 + 0.14 * sin(TimeVal * 1.9 + 0.9);
float mycLum  = saturate(dot(BaseCol, float3(0.24, 0.30, 0.46)) * 2.0);
float3 mycCol = lerp(float3(0.36, 0.20, 0.82), float3(0.72, 0.56, 1.05), mycLum);

float3 baseMyc  = mycCol * (mycMask * max(0.0, MyceliumPulse) * mycWave * (0.45 + 0.65 * mycLum) * 0.72);
float sapWave   = 0.60 + 0.40 * sin(TimeVal * 4.2 + mycLum * 3.0);
float3 sapPulse = float3(0.58, 0.22, 1.38) * (mycMask * saturate(SapRegenGlow) * sapWave * (0.35 + 0.65 * mycLum) * 0.52);

float expGuard = clamp(EyeInv.x, 0.32, 2.05);
return (baseMyc + sapPulse) * expGuard;
'''


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing UE asset: {path}")
    return a


def make_ci(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def import_tex(src: Path, name: str, srgb: bool, comp: u.TextureCompressionSettings, is_normal: bool = False) -> u.Texture2D:
    if not src.exists():
        raise FileNotFoundError(src)
    EAL.make_directory(DST_TEX)
    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = DST_TEX
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    tex = must_load(f"{DST_TEX}/{name}")
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("never_stream", False)
    if is_normal:
        tex.set_editor_property("flip_green_channel", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    else:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_CHARACTER)
    EAL.save_loaded_asset(tex, False)
    print(f"[UE-V7-TEX] {name:40s} srgb={srgb}", flush=True)
    return tex


def get_or_reset_material(name: str) -> u.Material:
    EAL.make_directory(DST_MAT)
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = must_load(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    return mat


def build_v7_summon_eye_mat(t_bc, t_orm, t_n, t_em) -> u.Material:
    mat = get_or_reset_material("M_RootseerLord_SummonEye")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("opacity_mask_clip_value", 0.35)

    e_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820, -400); e_bc.texture  = t_bc;  e_bc.sampler_type  = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    e_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820, -140); e_orm.texture = t_orm; e_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    e_n   = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820,  140); e_n.texture   = t_n;   e_n.sampler_type   = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    e_em  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820,  420); e_em.texture  = t_em;  e_em.sampler_type  = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR

    n_rc = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -380, -80)
    n_rc.set_editor_property("min_default", 0.08); n_rc.set_editor_property("max_default", 0.96)
    MEL.connect_material_expressions(e_orm, "G", n_rc, "")

    MEL.connect_material_property(e_bc,  "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(e_orm, "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_rc,  "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(e_orm, "B",   u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(e_n,   "RGB", u.MaterialProperty.MP_NORMAL)

    def sc(pname, dval, x, y):
        sp = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
        sp.set_editor_property("parameter_name", pname)
        sp.set_editor_property("default_value", float(dval))
        return sp

    e_time  = MEL.create_material_expression(mat, u.MaterialExpressionTime, -820, 640)
    p_alpha = sc("MaterializeAlpha", 1.0,  -820, 740)
    p_eye   = sc("EyeGlowIntensity", 1.25, -820, 840)
    p_myc   = sc("MyceliumPulse",    0.82, -820, 940)
    p_chg   = sc("ChargeViolet",     0.0,  -820, 1040)
    p_hit   = sc("HitFlash",         0.0,  -820, 1140)
    e_inv   = MEL.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -820, 1260)
    white   = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1100, 1260)
    white.set_editor_property("constant", u.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.connect_material_expressions(white, "", e_inv, "LightValueInput")
    e_spos  = MEL.create_material_expression(mat, u.MaterialExpressionScreenPosition, -820, 1380)

    c_em = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -320, 480)
    c_em.set_editor_property("description", "RootseerSummonEye_V7Emissive")
    c_em.set_editor_property("code", SUMMON_EYE_V7_EMISSIVE_HLSL)
    c_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_em.set_editor_property("inputs", [make_ci(k) for k in ("MaskRGB", "BaseCol", "TimeVal", "MaterializeAlpha", "EyeGlowIntensity", "MyceliumPulse", "ChargeViolet", "HitFlash", "EyeInv")])
    for expr, pin, dst in (
        (e_em, "RGB", "MaskRGB"), (e_bc, "RGB", "BaseCol"), (e_time, "", "TimeVal"),
        (p_alpha, "", "MaterializeAlpha"), (p_eye, "", "EyeGlowIntensity"), (p_myc, "", "MyceliumPulse"),
        (p_chg, "", "ChargeViolet"), (p_hit, "", "HitFlash"), (e_inv, "", "EyeInv"),
    ):
        MEL.connect_material_expressions(expr, pin, c_em, dst)
    MEL.connect_material_property(c_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    c_om = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -320, 920)
    c_om.set_editor_property("description", "RootseerSummonEye_V7Dissolve")
    c_om.set_editor_property("code", SUMMON_EYE_V7_MASK_HLSL)
    c_om.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    c_om.set_editor_property("inputs", [make_ci(k) for k in ("MaskRGB", "MaterializeAlpha", "ScreenPos")])
    MEL.connect_material_expressions(e_em, "RGB", c_om, "MaskRGB")
    MEL.connect_material_expressions(p_alpha, "", c_om, "MaterializeAlpha")
    MEL.connect_material_expressions(e_spos, "", c_om, "ScreenPos")
    MEL.connect_material_property(c_om, "", u.MaterialProperty.MP_OPACITY_MASK)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)
    print(f"[UE-V7-MAT] M_RootseerLord_SummonEye -> {mat.get_path_name()}", flush=True)
    return mat


def build_v7_root_wood_mat(t_bc, t_orm, t_n, t_em) -> u.Material:
    mat = get_or_reset_material("M_RootseerLord_RootWood")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    try:
        mat.set_editor_property("used_with_instanced_static_meshes", True)
    except Exception:
        pass

    e_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820, -400); e_bc.texture  = t_bc;  e_bc.sampler_type  = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    e_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820, -140); e_orm.texture = t_orm; e_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    e_n   = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820,  140); e_n.texture   = t_n;   e_n.sampler_type   = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    e_em  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820,  420); e_em.texture  = t_em;  e_em.sampler_type  = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    e_vc  = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor,   -820, -560)

    c_bc = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -360, -400)
    c_bc.set_editor_property("description", "RootseerRootWood_V7DarkWalnutAO")
    c_bc.set_editor_property("code", ROOT_WOOD_V7_BASECOLOR_HLSL)
    c_bc.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_bc.set_editor_property("inputs", [make_ci("BaseCol"), make_ci("VC")])
    MEL.connect_material_expressions(e_bc, "RGB", c_bc, "BaseCol")
    MEL.connect_material_expressions(e_vc, "",    c_bc, "VC")

    n_ao = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -380, -200)
    MEL.connect_material_expressions(e_orm, "R", n_ao, "A")
    MEL.connect_material_expressions(e_vc,  "R", n_ao, "B")

    n_rc = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -380, -60)
    n_rc.set_editor_property("min_default", 0.24); n_rc.set_editor_property("max_default", 0.96)
    MEL.connect_material_expressions(e_orm, "G", n_rc, "")

    MEL.connect_material_property(c_bc,  "",    u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_ao,  "",    u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_rc,  "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(e_orm, "B",   u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(e_n,   "RGB", u.MaterialProperty.MP_NORMAL)

    e_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -820, 660)
    p_myc  = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -820, 780)
    p_myc.set_editor_property("parameter_name", "MyceliumPulse"); p_myc.set_editor_property("default_value", 0.78)
    p_sap  = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -820, 900)
    p_sap.set_editor_property("parameter_name", "SapRegenGlow");  p_sap.set_editor_property("default_value", 0.0)
    e_inv  = MEL.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -820, 1020)
    white  = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1100, 1020)
    white.set_editor_property("constant", u.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.connect_material_expressions(white, "", e_inv, "LightValueInput")

    c_em = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -320, 560)
    c_em.set_editor_property("description", "RootseerRootWood_V7MyceliumEmissive")
    c_em.set_editor_property("code", ROOT_WOOD_V7_EMISSIVE_HLSL)
    c_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_em.set_editor_property("inputs", [make_ci(k) for k in ("MaskRGB", "BaseCol", "TimeVal", "MyceliumPulse", "SapRegenGlow", "EyeInv")])
    MEL.connect_material_expressions(e_em,   "RGB", c_em, "MaskRGB")
    MEL.connect_material_expressions(e_bc,   "RGB", c_em, "BaseCol")
    MEL.connect_material_expressions(e_time, "",    c_em, "TimeVal")
    MEL.connect_material_expressions(p_myc,  "",    c_em, "MyceliumPulse")
    MEL.connect_material_expressions(p_sap,  "",    c_em, "SapRegenGlow")
    MEL.connect_material_expressions(e_inv,  "",    c_em, "EyeInv")
    MEL.connect_material_property(c_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)
    print(f"[UE-V7-MAT] M_RootseerLord_RootWood -> {mat.get_path_name()}", flush=True)
    return mat


def import_v7_mesh(exp_dir: Path, name: str, mat: u.Material, sphere_r: float = 0.0) -> dict:
    EAL.make_directory(DST_MESH)
    lod0 = exp_dir / f"{name}_LOD0.fbx"
    if not lod0.exists():
        raise FileNotFoundError(lod0)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.auto_generate_collision = False
    sd.generate_lightmap_u_vs = False
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE

    task = u.AssetImportTask()
    task.filename = str(lod0)
    task.destination_path = DST_MESH
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sm: u.StaticMesh = must_load(f"{DST_MESH}/{name}")
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    sm.set_material(0, mat)
    for li in (1, 2):
        lp = exp_dir / f"{name}_LOD{li}.fbx"
        if lp.exists():
            SM_SUB.import_lod(sm, li, str(lp))
    try:
        sm.set_editor_property("auto_compute_lod_screen_size", False)
        SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.24, 0.08])
    except Exception:
        pass

    SM_SUB.remove_collisions(sm)
    if sphere_r > 1.0:
        body = sm.get_editor_property("body_setup")
        if body is None:
            SM_SUB.add_simple_collisions(sm, u.ScriptingCollisionShapeType.SPHERE)
            body = sm.get_editor_property("body_setup")
            SM_SUB.remove_collisions(sm)
        agg = body.get_editor_property("agg_geom")
        sph = u.KSphereElem()
        sph.set_editor_property("center", u.Vector(0.0, 0.0, 0.0))
        sph.set_editor_property("radius", float(sphere_r))
        agg.set_editor_property("sphere_elems", [sph])
        body.set_editor_property("agg_geom", agg)
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", body)
        cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)
        u.GeometryScript_Collision.set_simple_collision_of_static_mesh(cooked, sm, u.GeometryScriptSetSimpleCollisionOptions())

    sm.modify()
    EAL.save_loaded_asset(sm, False)
    sm2 = must_load(f"{DST_MESH}/{name}")
    n_lods = SM_SUB.get_lod_count(sm2)
    lod_tris = [int(sm2.get_num_triangles(i)) for i in range(n_lods)]
    b = sm2.get_bounds()
    info = {
        "asset": sm2.get_path_name(),
        "lods": n_lods,
        "lod_tris": lod_tris,
        "origin": [round(float(b.origin.x), 1), round(float(b.origin.y), 1), round(float(b.origin.z), 1)],
        "extent": [round(float(b.box_extent.x), 1), round(float(b.box_extent.y), 1), round(float(b.box_extent.z), 1)],
    }
    print(f"[UE-V7-MESH] {name:30s} | LODs={n_lods} {lod_tris} | origin={info['origin']} extent={info['extent']}", flush=True)
    return info


def main() -> None:
    t0 = time.time()
    # 1) Import 4 exact-transferred V7 SummonEye textures
    e_bc  = import_tex(TEX_DIR / "T_RootseerLord_SummonEye_BC.png",           "T_RootseerLord_SummonEye_BC",           True,  u.TextureCompressionSettings.TC_DEFAULT)
    e_orm = import_tex(TEX_DIR / "T_RootseerLord_SummonEye_ORM.png",          "T_RootseerLord_SummonEye_ORM",          False, u.TextureCompressionSettings.TC_MASKS)
    e_n   = import_tex(TEX_DIR / "T_RootseerLord_SummonEye_N.png",            "T_RootseerLord_SummonEye_N",            False, u.TextureCompressionSettings.TC_NORMALMAP, is_normal=True)
    e_em  = import_tex(TEX_DIR / "T_RootseerLord_SummonEye_EmissiveMask.png", "T_RootseerLord_SummonEye_EmissiveMask", False, u.TextureCompressionSettings.TC_DEFAULT)

    # 2) Import 4 sculpted dark-walnut RootWood textures
    w_bc  = import_tex(TEX_DIR / "T_RootseerLord_RootWood_BC.png",            "T_RootseerLord_RootWood_BC",            True,  u.TextureCompressionSettings.TC_DEFAULT)
    w_orm = import_tex(TEX_DIR / "T_RootseerLord_RootWood_ORM.png",           "T_RootseerLord_RootWood_ORM",           False, u.TextureCompressionSettings.TC_MASKS)
    w_n   = import_tex(TEX_DIR / "T_RootseerLord_RootWood_N.png",             "T_RootseerLord_RootWood_N",             False, u.TextureCompressionSettings.TC_NORMALMAP, is_normal=True)
    w_em  = import_tex(TEX_DIR / "T_RootseerLord_RootWood_EmissiveMask.png",  "T_RootseerLord_RootWood_EmissiveMask",  False, u.TextureCompressionSettings.TC_DEFAULT)

    m_eye  = build_v7_summon_eye_mat(e_bc, e_orm, e_n, e_em)
    m_wood = build_v7_root_wood_mat(w_bc, w_orm, w_n, w_em)

    meshes = {
        "SM_RootseerLord_SummonEye":     import_v7_mesh(EXP_EYE_DIR, "SM_RootseerLord_SummonEye",     m_eye,  sphere_r=30.0),
        "SM_RootseerLord_AnchoredRoots": import_v7_mesh(EXP_P2_DIR,  "SM_RootseerLord_AnchoredRoots", m_wood, sphere_r=0.0),
        "SM_RootseerLord_EntangleRoot":  import_v7_mesh(EXP_P2_DIR,  "SM_RootseerLord_EntangleRoot",  m_wood, sphere_r=0.0),
        "SM_RootseerLord_RootCage":      import_v7_mesh(EXP_P2_DIR,  "SM_RootseerLord_RootCage",      m_wood, sphere_r=0.0),
    }

    receipt = {
        "batch": "RootseerLord_V7_PureEyeAndSculptedRoots_UE5_20261215",
        "elapsed_s": round(time.time() - t0, 2),
        "materials": [m_eye.get_path_name(), m_wood.get_path_name()],
        "meshes": meshes,
        "status": "PASS",
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[ROOTSEER-V7-UE5-IMPORT-DONE] Imported 8 textures + 2 SM6 mats + 4 V7 meshes in {receipt['elapsed_s']}s -> {RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
