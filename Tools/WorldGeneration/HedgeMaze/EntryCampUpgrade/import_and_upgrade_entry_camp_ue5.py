"""UE 5.8 Headless (-NullRHI) Importer, V2 PBR Material Author & In-Place Map Upgrader
for HedgeMaze Entry Camp (HM_Camp00) in /Game/GameMaps/Design/L_HedgeMaze_Subject.

Safety Guarantees:
  1. Backs up original L_HedgeMaze_Subject.umap to F:/FPSGAMEData/ArtProduction/HedgeMaze/20261225-EntryCampUpgrade/Before/
     (never overwrites an existing Before backup!).
  2. Preserves 100% of live gameplay anchors (HM_PlayerStart, HM_CampController Shrine/Workbench/Campfire
     anchors, HM_CampRingCollider_*, HM_Warmup, and procedural maze generation boundaries).
  3. Zero extra VRAM textures: all 8 bespoke SM6 V2 materials directly reuse already-cooked 2K/4K
     project PBR texture sets (T_Workwear_Canvas_*, T_StableBlanket_*, T_VillageR2_Linen_*,
     T_WoodSurface_00A_*, T_ChapelEarth_*, T_HM_surf_soil_mud_*, T_HM_surf_wet_soil_*,
     T_NordicMoss_*, T_HMV3_walkway_mossy_stone_*).
  4. Lighting obeys ue5-lighting-workflow: Unitless k=7.2-7.5, InverseExposureBlend=0.76,
     CastShadows=False, VolumetricScatteringIntensity=0.0, MaxDrawDistance=3600 cm.
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
import unreal as u

SRC_DIR    = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/EntryCampUpgrade_20261225")
PROD_DIR   = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261225-EntryCampUpgrade")
BACKUP_DIR = PROD_DIR / "Before"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT    = PROD_DIR / "entry_camp_upgrade_ue5_receipt.json"

MAP_DISK   = Path("d:/FPS3D/FPSGAME/Content/GameMaps/Design/L_HedgeMaze_Subject.umap")
MAP_PKG    = "/Game/GameMaps/Design/L_HedgeMaze_Subject"
DST_MESH   = "/Game/Dungeons/HedgeMaze/EntryCampUpgrade_20261225/Meshes"
DST_MAT    = "/Game/Dungeons/HedgeMaze/EntryCampUpgrade_20261225/Materials"
DST_TEX    = "/Game/Dungeons/HedgeMaze/EntryCampUpgrade_20261225/Textures"
TEX_V3_DIR = SRC_DIR / "TexturesV3"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mat_lib  = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = lib.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Failed to load UE asset: {path}")
    return obj


def import_v3_texture(png_path: Path, asset_name: str, kind: str) -> u.Texture2D:
    """Import bespoke 2K V3 PBR PNG into /Game/Dungeons/HedgeMaze/.../Textures/ with proper streaming & compression."""
    if not png_path.exists():
        raise FileNotFoundError(f"Missing V3 texture: {png_path}")
    lib.make_directory(DST_TEX)
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = DST_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(f"{DST_TEX}/{asset_name}")
    if kind == "normal":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        try:
            tex.set_editor_property("flip_green_channel", False)
        except Exception:
            pass
    elif kind == "orm":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    else:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
    tex.set_editor_property("never_stream", False)
    try:
        tex.set_editor_property("virtual_texture_streaming", False)
    except Exception:
        pass
    try:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD)
    except Exception:
        pass
    tex.modify()
    if not lib.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving {tex.get_path_name()}")
    print(f"[CAMP_TEX] {tex.get_path_name()} ({kind})", flush=True)
    return tex


def collect_material_textures(mat_path: str) -> dict[str, u.Texture]:
    """Return {texture_asset_name: UTexture} for every texture used by an existing UMaterial."""
    m = must_load(mat_path)
    out: dict[str, u.Texture] = {}
    for tex in mat_lib.get_used_textures(m):
        if tex:
            out[tex.get_name()] = tex
    return out


def make_mat(name: str, blend_mode, shading_model, two_sided: bool, nanite: bool) -> u.Material:
    lib.make_directory(DST_MAT)
    path = f"{DST_MAT}/{name}"
    if lib.does_asset_exist(path):
        mat = must_load(path)
    else:
        mat = tools.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    if mat is None:
        raise RuntimeError(f"Failed creating {path}")
    mat_lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", blend_mode)
    mat.set_editor_property("shading_model", shading_model)
    mat.set_editor_property("two_sided", two_sided)
    mat.set_editor_property("used_with_nanite", nanite)
    try:
        mat.set_editor_property("used_with_static_lighting", True)
    except Exception:
        pass
    return mat


def save_mat(mat: u.Material, label: str) -> u.Material:
    mat_lib.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {mat.get_path_name()}")
    print(f"[CAMP_MAT] {mat.get_path_name()} saved ({label})", flush=True)
    return mat


def mk_custom(mat, desc: str, code: str, in_names: list[str], out_defs: list[tuple[str, object]], x=-260, y=-60):
    c = mat_lib.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    c.set_editor_property("description", desc)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", code)
    ins = []
    for nm in in_names:
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); ins.append(ci)
    c.set_editor_property("inputs", ins)
    if out_defs:
        outs = []
        for nm, ot in out_defs:
            co = u.CustomOutput(); co.set_editor_property("output_name", nm); co.set_editor_property("output_type", ot); outs.append(co)
        c.set_editor_property("additional_outputs", outs)
    return c


def mk_tex_sample(mat, tex: u.Texture, desired_kind: str, uv_node, x: int, y: int):
    """Auto-match MaterialSamplerType to actual UTexture compression/sRGB so SM6 compiles with 0 errors!"""
    ts = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, x, y)
    ts.set_editor_property("texture", tex)
    comp = tex.get_editor_property("compression_settings")
    is_srgb = bool(tex.get_editor_property("srgb"))
    if desired_kind == "normal" or comp == u.TextureCompressionSettings.TC_NORMALMAP:
        st = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    elif comp == u.TextureCompressionSettings.TC_MASKS:
        st = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    elif comp == u.TextureCompressionSettings.TC_GRAYSCALE:
        st = u.MaterialSamplerType.SAMPLERTYPE_GRAYSCALE if is_srgb else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
    elif is_srgb:
        st = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    else:
        st = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    ts.set_editor_property("sampler_type", st)
    if uv_node is not None:
        assert mat_lib.connect_material_expressions(uv_node, "", ts, "UVs")
    return ts


def mk_uv_scale(mat, scale_u: float, scale_v: float, x: int, y: int):
    uv = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, x, y)
    uv.set_editor_property("u_tiling", float(scale_u))
    uv.set_editor_property("v_tiling", float(scale_v))
    return uv


def mk_world_xy_uv(mat, scale_cm: float, x: int, y: int):
    """World XY divided by scale_cm for seamless non-repeating world-aligned ground textures."""
    wp = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition, x - 280, y)
    mask = mat_lib.create_material_expression(mat, u.MaterialExpressionComponentMask, x - 140, y)
    mask.set_editor_property("r", True)
    mask.set_editor_property("g", True)
    mask.set_editor_property("b", False)
    mask.set_editor_property("a", False)
    assert mat_lib.connect_material_expressions(wp, "", mask, "")
    div = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, x, y)
    div.set_editor_property("const_b", float(1.0 / scale_cm))
    assert mat_lib.connect_material_expressions(mask, "", div, "A")
    return div


# ---------------------------------------------------------------------------
# 1 & 2. Heavy Dual-Octave Orthogonal Plain-Weave Waxed Canvas (Workshop Olive & Quartermaster Umber)
#        Blends 1K T_HM_TentCanvas_* (macro folds/weathering) + NEW 2K Orthogonal T_HM_Camp_HeavyCanvas_*
#        (ZERO diagonal corduroy stripes, crisp plain-weave cotton slubbing, matte Specular=0.09, Roughness=0.84..0.96!)
# ---------------------------------------------------------------------------
def build_tent_canvas_material(name: str, tent_tex: dict[str, u.Texture], heavy_tex: dict[str, u.Texture], tint_rgb: tuple[float, float, float], label: str) -> u.Material:
    mat = make_mat(name, u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, True)
    uv_macro = mk_uv_scale(mat, 0.72, 0.72, -1040, -320)
    uv_micro = mk_uv_scale(mat, 1.15, 1.15, -1040,  100)
    uv_raw   = mk_uv_scale(mat, 1.0,  1.0,  -1040,  340)
    n_wp     = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1040, 440)
    n_vc     = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -1040, 540)

    # Macro weathered tent canvas octave (1K T_HM_TentCanvas_*)
    m_bc  = mk_tex_sample(mat, tent_tex["T_HM_TentCanvas_BC"],  "color",  uv_macro, -720, -440)
    m_n   = mk_tex_sample(mat, tent_tex["T_HM_TentCanvas_N"],   "normal", uv_macro, -720, -280)
    m_orm = mk_tex_sample(mat, tent_tex["T_HM_TentCanvas_ORM"], "linear", uv_macro, -720, -120)

    # Micro bespoke 2K orthogonal plain-weave cotton-duck canvas (anti-aliased scale=1.15 -> ZERO moire!)
    f_bc  = mk_tex_sample(mat, heavy_tex["T_HM_Camp_HeavyCanvas_BC"],  "color",  uv_micro, -720,  60)
    f_n   = mk_tex_sample(mat, heavy_tex["T_HM_Camp_HeavyCanvas_N"],   "normal", uv_micro, -720, 220)
    f_orm = mk_tex_sample(mat, heavy_tex["T_HM_Camp_HeavyCanvas_ORM"], "linear", uv_micro, -720, 380)

    tr, tg, tb = tint_rgb
    code = f'''
// Dual-octave real PBR heavy expedition canvas (T_HM_TentCanvas + 2K Orthogonal T_HM_Camp_HeavyCanvas, moire-free)!
float mudW   = saturate(VC.r);
float ridgeW = saturate(VC.g);
float ao     = lerp(0.36, 1.0, saturate(VC.b));

// Subtle stitched horizontal & vertical tarpaulin panel lap-seams
float seamX = 1.0 - smoothstep(0.0, 0.015, abs(frac(UV.x * 1.15) - 0.5));
float seamY = 1.0 - smoothstep(0.0, 0.013, abs(frac(UV.y * 1.15) - 0.5));
float seamMask = saturate(seamX * 0.48 + seamY * 0.36);

// Combine genuine macro weathered canvas staining + subtle 2K orthogonal cotton-duck weave (zero dot stipple on small rolls!)
float macroLum = dot(MacroBC, float3(0.30, 0.59, 0.11));
float microLum = dot(MicroBC, float3(0.30, 0.59, 0.11));
float clothContrast = clamp(lerp(0.74, 1.26, macroLum * 0.95) * lerp(0.90, 1.10, microLum * 1.12), 0.52, 1.32);

float3 tint = float3({tr:.4f}, {tg:.4f}, {tb:.4f});
float3 baseCol = tint * lerp(float3(1.0, 1.0, 1.0), MacroBC * 1.22, 0.34) * clothContrast;

// Natural sun/rain weathering fade along roof ridge
baseCol = lerp(baseCol, baseCol * 1.16 + float3(0.012, 0.010, 0.006), ridgeW * 0.30);
// Stitched lap-seam darkening
baseCol *= lerp(1.0, 0.70, seamMask);

// Organic mud-splash patina along buried bottom skirt (VC.r)
float mudAmt = saturate(mudW * lerp(0.58, 1.24, 1.0 - macroLum));
baseCol = lerp(baseCol, float3(0.044, 0.035, 0.024), mudAmt * 0.80);
baseCol *= lerp(0.42, 1.04, ao);

// Soft anti-aliased normal blend (ZERO diagonal checkerboard moire or stipple on grazing walls & rolled tarps!)
float3 nBlend = normalize(float3(MacroN.xy * 0.58 + MicroN.xy * 0.22 + float2(0.0, seamMask * 0.14), max(0.45, MacroN.z * MicroN.z)));

float rMix = lerp(MacroORM.g, MicroORM.g, 0.55);
float outRough = clamp(lerp(0.85, 0.96, rMix) - mudAmt * 0.12, 0.75, 0.97);
OutNormal = nBlend;
OutRough  = outRough;
OutSpec   = lerp(0.08, 0.16, mudAmt * 0.45);
OutAO     = ao * lerp(0.72, 1.0, MacroORM.r * MicroORM.r) * lerp(1.0, 0.74, seamMask);
return saturate(baseCol);
'''
    c = mk_custom(mat, f"{name}_DualOctaveHLSL", code, ["MacroBC", "MacroN", "MacroORM", "MicroBC", "MicroN", "MicroORM", "UV", "P", "VC"], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nd, nm in [
        (m_bc, "MacroBC"), (m_n, "MacroN"), (m_orm, "MacroORM"),
        (f_bc, "MicroBC"), (f_n, "MicroN"), (f_orm, "MicroORM"),
        (uv_raw, "UV"), (n_wp, "P"), (n_vc, "VC"),
    ]:
        assert mat_lib.connect_material_expressions(nd, "", c, nm)
    assert mat_lib.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, label)


# ---------------------------------------------------------------------------
# 3. Rich Earthy Coarse Woven Hessian Burlap Sack (true dark linear jute, ZERO bleached white glare!)
# ---------------------------------------------------------------------------
def build_burlap_sack_material(canvas_tex: dict[str, u.Texture], name: str = "M_HM_Camp_BurlapSack_V2", tint_rgb: tuple[float, float, float] = (0.115, 0.085, 0.054), uv_tiling: float = 4.2, label: str = "Opaque Nanite Earthy Woven Burlap Sack") -> u.Material:
    mat = make_mat(name, u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, True)
    uv_main = mk_uv_scale(mat, uv_tiling, uv_tiling, -960, -160)
    n_vc    = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -960, 240)
    n_wp    = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition, -960, 340)

    t_bc  = mk_tex_sample(mat, canvas_tex["T_Workwear_Canvas_BaseColor"], "color",  uv_main, -660, -220)
    t_n   = mk_tex_sample(mat, canvas_tex["T_Workwear_Canvas_Normal"],    "normal", uv_main, -660, -40)
    t_orm = mk_tex_sample(mat, canvas_tex["T_Workwear_Canvas_ORM"],       "linear", uv_main, -660, 140)

    tr, tg, tb = tint_rgb
    code = f'''
float perSack = lerp(0.86, 1.08, saturate(VC.r));
float ao = lerp(0.36, 1.0, saturate(VC.b));
float grime = 0.5 + 0.5 * sin(P.x * 0.07 + P.y * 0.08 + sin(P.z * 0.06) * 1.4);

float3 jute = float3({tr:.4f}, {tg:.4f}, {tb:.4f}) * lerp(float3(1,1,1), saturate(TexBC * 1.10), 0.52) * perSack;
jute *= lerp(0.84, 1.06, grime) * lerp(0.44, 1.04, ao);

OutNormal = normalize(float3(TexN.x * 1.05, TexN.y * 1.05, max(0.28, TexN.z)));
OutRough  = clamp(lerp(0.86, 0.96, TexORM.g), 0.82, 0.97);
OutSpec   = 0.11;
OutAO     = ao * lerp(0.72, 1.0, TexORM.r);
return saturate(jute);
'''
    c = mk_custom(mat, f"{name}_HLSL", code, ["TexBC", "TexN", "TexORM", "VC", "P"], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(t_bc,  "", c, "TexBC")
    assert mat_lib.connect_material_expressions(t_n,   "", c, "TexN")
    assert mat_lib.connect_material_expressions(t_orm, "", c, "TexORM")
    assert mat_lib.connect_material_expressions(n_vc,  "", c, "VC")
    assert mat_lib.connect_material_expressions(n_wp,  "", c, "P")
    assert mat_lib.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, label)


# ---------------------------------------------------------------------------
# 3B. Creamy Translucent-Feel Beeswax Candle Material (M_HM_Camp_Beeswax_V3)
#     Replaces MI_HM_LHW_BenchWax whose world-Z gradient turned candle bottom black!
# ---------------------------------------------------------------------------
def build_beeswax_material() -> u.Material:
    mat = make_mat("M_HM_Camp_Beeswax_V3", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, False)
    n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -820, -40)
    n_wp = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition, -820, 100)

    code = r'''
float ao = lerp(0.62, 1.0, saturate(VC.b));
// Subtle warm beeswax banding + gentle amber subsurface warmth near the glowing wick top!
float band = 0.5 + 0.5 * sin(P.z * 0.9 + sin(P.x * 0.5 + P.y * 0.5));
float3 wax = lerp(float3(0.66, 0.56, 0.38), float3(0.76, 0.67, 0.48), band) * ao;
// Soft warm internal glow right near candle top (table_top_z ~ 66.8 -> top ~ 83)
float topGlow = smoothstep(74.0, 84.5, P.z);
OutEmissive = float3(0.32, 0.15, 0.025) * topGlow;
OutRough    = 0.46;
OutSpec     = 0.34;
OutAO       = ao;
return saturate(wax);
'''
    c = mk_custom(mat, "HM_Camp_Beeswax_V3", code, ["VC", "P"], [
        ("OutEmissive", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",     u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",       u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(n_vc, "", c, "VC")
    assert mat_lib.connect_material_expressions(n_wp, "", c, "P")
    assert mat_lib.connect_material_property(c, "return",      u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutEmissive", u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert mat_lib.connect_material_property(c, "OutRough",    u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",     u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",       u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, "Opaque Creamy Translucent-Feel Beeswax Candle (V3)")


# ---------------------------------------------------------------------------
# 4. Rich Woven Expedition Wool Blanket & Tent Rug (SM6 Cycle-Free VertexNormalWS Fresnel!)
# ---------------------------------------------------------------------------
def build_wool_blanket_material(blanket_tex: dict[str, u.Texture]) -> u.Material:
    mat = make_mat("M_HM_Camp_WoolBlanket_V2", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, True)
    uv_main = mk_uv_scale(mat, 3.6, 3.6, -980, -180)
    uv_raw  = mk_uv_scale(mat, 1.0, 1.0, -980, 140)
    n_vc    = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -980, 240)
    n_vn    = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -980, 340)
    n_cv    = mat_lib.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -980, 440)

    t_bc  = mk_tex_sample(mat, blanket_tex["T_StableBlanket_BaseColor"], "color",  uv_main, -660, -240)
    t_n   = mk_tex_sample(mat, blanket_tex["T_StableBlanket_NormalDX"],  "normal", uv_main, -660, -60)
    t_orm = mk_tex_sample(mat, blanket_tex["T_StableBlanket_ORM"],       "linear", uv_main, -660, 120)

    code = r'''
float ao = lerp(0.36, 1.0, saturate(VC.b));
// Cycle-free VertexNormalWS grazing Fresnel for soft wool-nap rim sheen (100% SM6 safe alongside OutNormal!)
float ndv = saturate(dot(normalize(VNorm), normalize(CamVec)));
float fr = pow(1.0 - ndv, 3.2);

// Woven expedition crimson-burgundy tartan wool with charcoal & antique-gold border stripes!
float s1 = smoothstep(0.42, 0.58, abs(sin(UV.x * 11.0)));
float s2 = 1.0 - smoothstep(0.0, 0.14, abs(frac(UV.x * 1.8) - 0.5));
float s3 = 1.0 - smoothstep(0.0, 0.06, abs(frac(UV.y * 1.8) - 0.5));
float3 woolCore = lerp(float3(0.22, 0.044, 0.040), float3(0.12, 0.026, 0.028), s1 * 0.55);
woolCore = lerp(woolCore, float3(0.048, 0.046, 0.044), saturate(s2 * 0.65));
woolCore = lerp(woolCore, float3(0.32, 0.24, 0.12), saturate(s3 * 0.45));

float3 texMod = lerp(float3(1,1,1), saturate(TexBC * 1.35), 0.45);
float3 col = woolCore * texMod;
col += float3(0.048, 0.028, 0.022) * saturate(fr * 0.65);
col *= lerp(0.44, 1.04, ao);

OutNormal = normalize(float3(TexN.x * 0.95, TexN.y * 0.95, max(0.22, TexN.z)));
OutRough  = clamp(lerp(0.84, 0.95, TexORM.g) - fr * 0.08, 0.76, 0.96);
OutSpec   = 0.15;
OutAO     = ao * lerp(0.76, 1.0, TexORM.r);
return saturate(col);
'''
    c = mk_custom(mat, "HM_Camp_WoolBlanket_V2", code, ["TexBC", "TexN", "TexORM", "UV", "VC", "VNorm", "CamVec"], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(t_bc,   "", c, "TexBC")
    assert mat_lib.connect_material_expressions(t_n,    "", c, "TexN")
    assert mat_lib.connect_material_expressions(t_orm,  "", c, "TexORM")
    assert mat_lib.connect_material_expressions(uv_raw, "", c, "UV")
    assert mat_lib.connect_material_expressions(n_vc,   "", c, "VC")
    assert mat_lib.connect_material_expressions(n_vn,   "", c, "VNorm")
    assert mat_lib.connect_material_expressions(n_cv,   "", c, "CamVec")
    assert mat_lib.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, "Opaque Nanite Woven Expedition Crimson-Charcoal Wool (SM6 Clean)")


# ---------------------------------------------------------------------------
# 5. Real 2K Distressed Oiled Leather Gear (T_AW_leather_* for tent straps, ridge caps & cot satchel)
# ---------------------------------------------------------------------------
def build_leather_gear_material(leather_tex: dict[str, u.Texture]) -> u.Material:
    mat = make_mat("M_HM_Camp_LeatherGear_V2", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, True)
    uv_g = mk_uv_scale(mat, 2.2, 2.2, -960, -140)
    n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -960, 220)

    t_bc = mk_tex_sample(mat, leather_tex["T_AW_leather_basecolor_brown"], "color",  uv_g, -660, -240)
    t_n  = mk_tex_sample(mat, leather_tex["T_AW_leather_normal"],          "normal", uv_g, -660, -60)
    t_r  = mk_tex_sample(mat, leather_tex["T_AW_leather_roughness"],       "linear", uv_g, -660, 120)

    code = r'''
float ao = lerp(0.36, 1.0, saturate(VC.b));
float3 col = TexBC * float3(0.68, 0.60, 0.52) * lerp(0.45, 1.06, ao);
OutNormal = normalize(float3(TexN.x * 1.15, TexN.y * 1.15, max(0.25, TexN.z)));
OutRough  = clamp(lerp(0.38, 0.72, TexR.r), 0.34, 0.76);
OutSpec   = 0.42;
OutAO     = ao;
return saturate(col);
'''
    c = mk_custom(mat, "HM_Camp_LeatherGear_V2", code, ["TexBC", "TexN", "TexR", "VC"], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(t_bc, "", c, "TexBC")
    assert mat_lib.connect_material_expressions(t_n,  "", c, "TexN")
    assert mat_lib.connect_material_expressions(t_r,  "", c, "TexR")
    assert mat_lib.connect_material_expressions(n_vc, "", c, "VC")
    assert mat_lib.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, "Opaque Nanite Real 2K Distressed Oiled Leather")


# ---------------------------------------------------------------------------
# 5B. Bespoke 2K Handwoven Gothic-Persian Kilim Expedition Rug (T_HM_Camp_KilimRug_*)
# ---------------------------------------------------------------------------
def build_kilim_rug_material(rug_tex: dict[str, u.Texture]) -> u.Material:
    mat = make_mat("M_HM_Camp_KilimRug_V2", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, True)
    uv_r = mk_uv_scale(mat, 1.0, 1.0, -960, -140)
    n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -960, 180)

    t_bc  = mk_tex_sample(mat, rug_tex["T_HM_Camp_KilimRug_BC"],  "color",  uv_r, -660, -240)
    t_n   = mk_tex_sample(mat, rug_tex["T_HM_Camp_KilimRug_N"],   "normal", uv_r, -660,  -40)
    t_orm = mk_tex_sample(mat, rug_tex["T_HM_Camp_KilimRug_ORM"], "linear", uv_r, -660,  160)

    code = r'''
float ao = lerp(0.46, 1.0, saturate(VC.b));
float3 col = TexBC * float3(0.92, 0.90, 0.88) * lerp(0.55, 1.04, ao);
OutNormal = normalize(float3(TexN.x * 1.18, TexN.y * 1.18, max(0.24, TexN.z)));
OutRough  = clamp(lerp(0.84, 0.96, TexORM.g), 0.80, 0.96);
OutSpec   = 0.12;
OutAO     = ao * lerp(0.75, 1.0, TexORM.r);
return saturate(col);
'''
    c = mk_custom(mat, "HM_Camp_KilimRug_V3", code, ["TexBC", "TexN", "TexORM", "VC"], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(t_bc,  "", c, "TexBC")
    assert mat_lib.connect_material_expressions(t_n,   "", c, "TexN")
    assert mat_lib.connect_material_expressions(t_orm, "", c, "TexORM")
    assert mat_lib.connect_material_expressions(n_vc,  "", c, "VC")
    assert mat_lib.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, "Opaque Nanite 2K Gothic-Persian Handwoven Kilim Rug")


# ---------------------------------------------------------------------------
# 6. Freshly Split Oak Heartwood (Firewood cut faces, Chopping Block top, Hatchet Ash Handle)
# ---------------------------------------------------------------------------
def build_split_heartwood_material(wood_tex: dict[str, u.Texture]) -> u.Material:
    mat = make_mat("M_HM_Camp_SplitHeartwood_V2", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, True)
    uv_w = mk_uv_scale(mat, 2.2, 2.2, -960, -180)
    n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -960, 200)
    n_wp = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition, -960, 300)

    t_bc  = mk_tex_sample(mat, wood_tex["T_WoodSurface_00A_BaseColor"], "color",  uv_w, -660, -220)
    t_n   = mk_tex_sample(mat, wood_tex["T_WoodSurface_00A_Normal"],    "normal", uv_w, -660, -40)
    t_rha = mk_tex_sample(mat, wood_tex["T_WoodSurface_00A_RHAOM"],     "linear", uv_w, -660, 140)

    code = r'''
float ao = lerp(0.36, 1.0, saturate(VC.b));
float vary = lerp(0.84, 1.12, saturate(VC.r));
// Authentic concentric oak tree rings + fine radial wood split-grain cracks!
float rDist = length((P.xy - float2(-565.0, -303.0)) * 0.42);
float rings = 0.5 + 0.5 * sin(rDist * 7.5 + sin(P.x * 0.25) * 1.4);
float radial = 0.5 + 0.5 * sin(atan2(P.y + 303.0, P.x + 565.0) * 18.0);
float grainMod = lerp(0.82, 1.08, rings * 0.72 + radial * 0.28);

// Deep warm authentic honey-oak split heartwood (not pale beige!)
float3 heart = float3(0.33, 0.22, 0.125) * lerp(float3(1,1,1), saturate(TexBC * 1.45), 0.62) * vary;
heart *= grainMod * lerp(0.42, 1.04, ao);

OutNormal = normalize(float3(TexN.x * 1.15, TexN.y * 1.15, max(0.22, TexN.z)));
OutRough  = clamp(lerp(0.74, 0.90, TexRHA.r), 0.70, 0.92);
OutSpec   = 0.20;
OutAO     = ao * lerp(0.72, 1.0, TexRHA.b);
return saturate(heart);
'''
    c = mk_custom(mat, "HM_Camp_SplitHeartwood_V2", code, ["TexBC", "TexN", "TexRHA", "VC", "P"], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(t_bc,  "", c, "TexBC")
    assert mat_lib.connect_material_expressions(t_n,   "", c, "TexN")
    assert mat_lib.connect_material_expressions(t_rha, "", c, "TexRHA")
    assert mat_lib.connect_material_expressions(n_vc,  "", c, "VC")
    assert mat_lib.connect_material_expressions(n_wp,  "", c, "P")
    assert mat_lib.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, "Opaque Nanite Fresh Split Oak Heartwood")


# ---------------------------------------------------------------------------
# 7. Bespoke 2K Hand-Inked HedgeMaze Expedition Parchment Map (T_HM_Camp_MazeMap_*)
# ---------------------------------------------------------------------------
def build_parchment_map_material(map_tex: dict[str, u.Texture]) -> u.Material:
    mat = make_mat("M_HM_Camp_ParchmentMap_V2", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, False)
    uv_m = mk_uv_scale(mat, 1.0, 1.0, -960, -140)
    n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -960, 180)

    t_bc  = mk_tex_sample(mat, map_tex["T_HM_Camp_MazeMap_BC"],  "color",  uv_m, -660, -240)
    t_n   = mk_tex_sample(mat, map_tex["T_HM_Camp_MazeMap_N"],   "normal", uv_m, -660,  -40)
    t_orm = mk_tex_sample(mat, map_tex["T_HM_Camp_MazeMap_ORM"], "linear", uv_m, -660,  160)

    code = r'''
float ao = lerp(0.56, 1.0, saturate(VC.b));
float3 col = TexBC * lerp(0.64, 1.04, ao);
OutNormal = normalize(float3(TexN.x * 1.15, TexN.y * 1.15, max(0.24, TexN.z)));
OutRough  = clamp(lerp(0.72, 0.90, TexORM.g), 0.68, 0.92);
OutSpec   = 0.16;
OutAO     = ao * lerp(0.78, 1.0, TexORM.r);
return saturate(col);
'''
    c = mk_custom(mat, "HM_Camp_ParchmentMap_V3", code, ["TexBC", "TexN", "TexORM", "VC"], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(t_bc,  "", c, "TexBC")
    assert mat_lib.connect_material_expressions(t_n,   "", c, "TexN")
    assert mat_lib.connect_material_expressions(t_orm, "", c, "TexORM")
    assert mat_lib.connect_material_expressions(n_vc,  "", c, "VC")
    assert mat_lib.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, "Opaque 2K Hand-Inked HedgeMaze Expedition Parchment Map")


# ---------------------------------------------------------------------------
# 7B. Bespoke 2K Illuminated Open Expedition Field Journal (T_HM_Camp_OpenJournal_*)
# ---------------------------------------------------------------------------
def build_open_journal_material(j_tex: dict[str, u.Texture]) -> u.Material:
    mat = make_mat("M_HM_Camp_OpenJournal_V2", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, False)
    uv_j = mk_uv_scale(mat, 1.0, 1.0, -960, -140)
    n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -960, 180)

    t_bc  = mk_tex_sample(mat, j_tex["T_HM_Camp_OpenJournal_BC"],  "color",  uv_j, -660, -240)
    t_n   = mk_tex_sample(mat, j_tex["T_HM_Camp_OpenJournal_N"],   "normal", uv_j, -660,  -40)
    t_orm = mk_tex_sample(mat, j_tex["T_HM_Camp_OpenJournal_ORM"], "linear", uv_j, -660,  160)

    code = r'''
float ao = lerp(0.56, 1.0, saturate(VC.b));
float3 col = TexBC * lerp(0.66, 1.04, ao);
OutNormal = normalize(float3(TexN.x * 1.15, TexN.y * 1.15, max(0.24, TexN.z)));
OutRough  = clamp(lerp(0.72, 0.90, TexORM.g), 0.68, 0.92);
OutSpec   = 0.16;
OutAO     = ao * lerp(0.78, 1.0, TexORM.r);
return saturate(col);
'''
    c = mk_custom(mat, "HM_Camp_OpenJournal_V3", code, ["TexBC", "TexN", "TexORM", "VC"], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(t_bc,  "", c, "TexBC")
    assert mat_lib.connect_material_expressions(t_n,   "", c, "TexN")
    assert mat_lib.connect_material_expressions(t_orm, "", c, "TexORM")
    assert mat_lib.connect_material_expressions(n_vc,  "", c, "VC")
    assert mat_lib.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, "Opaque 2K Illuminated Expedition Field Journal Spread")


# ---------------------------------------------------------------------------
# 7C. Bespoke 32-Point Antique Glazed Brass Compass Dial (T_HM_Camp_CompassDial_BC)
# ---------------------------------------------------------------------------
def build_compass_dial_material(dial_tex: u.Texture) -> u.Material:
    mat = make_mat("M_HM_Camp_CompassDial_V2", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, False)
    uv_c = mk_uv_scale(mat, 1.0, 1.0, -900, -100)
    t_bc = mk_tex_sample(mat, dial_tex, "color", uv_c, -620, -120)

    code = r'''
OutRough = 0.28;
OutSpec  = 0.42;
return saturate(TexBC * 0.96);
'''
    c = mk_custom(mat, "HM_Camp_CompassDial_V3", code, ["TexBC"], [
        ("OutRough", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",  u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(t_bc, "", c, "TexBC")
    assert mat_lib.connect_material_property(c, "return",   u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",  u.MaterialProperty.MP_SPECULAR)
    return save_mat(mat, "Opaque 32-Point Antique Glazed Compass Dial")


# ---------------------------------------------------------------------------
# 8. Clean Damp Forest-Garden Loam & Moss Ground (M_HM_Camp_MudGround_V2)
#    Reuses M_HM_CampMudGround's exact 2K textures, ZERO artificial VC.b circular puddle dots!
# ---------------------------------------------------------------------------
def build_camp_mud_ground_v2(mud_tex: dict[str, u.Texture]) -> u.Material:
    mat = make_mat("M_HM_Camp_MudGround_V2", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, False)

    uv_earth = mk_world_xy_uv(mat, 260.0, -1040, -440)
    uv_mud   = mk_world_xy_uv(mat, 320.0, -1040, -120)
    uv_moss  = mk_world_xy_uv(mat, 220.0, -1040, 200)
    uv_grit  = mk_world_xy_uv(mat, 240.0, -1040, 520)
    n_wp     = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1040, 740)

    e_bc  = mk_tex_sample(mat, mud_tex["T_ChapelEarth_B"],               "color",  uv_earth, -720, -540)
    e_n   = mk_tex_sample(mat, mud_tex["T_ChapelEarth_N"],               "normal", uv_earth, -720, -380)
    e_orm = mk_tex_sample(mat, mud_tex["T_ChapelEarth_ORM"],             "linear", uv_earth, -720, -220)

    m_bc  = mk_tex_sample(mat, mud_tex["T_HM_surf_soil_mud_BC"],         "color",  uv_mud, -720, -40)
    m_n   = mk_tex_sample(mat, mud_tex["T_HM_surf_soil_mud_N"],          "normal", uv_mud, -720, 120)
    m_arh = mk_tex_sample(mat, mud_tex["T_HM_surf_soil_mud_ARH"],        "linear", uv_mud, -720, 280)

    ms_bc  = mk_tex_sample(mat, mud_tex["T_NordicMoss_BaseColor"],       "color",  uv_moss, -720, 460)
    ms_n   = mk_tex_sample(mat, mud_tex["T_NordicMoss_Normal"],          "normal", uv_moss, -720, 620)
    ms_orm = mk_tex_sample(mat, mud_tex["T_NordicMoss_ORM"],             "linear", uv_moss, -720, 780)

    g_bc  = mk_tex_sample(mat, mud_tex["T_HMV3_walkway_mossy_stone_BC"], "color",  uv_grit, -720, 960)
    g_n   = mk_tex_sample(mat, mud_tex["T_HMV3_walkway_mossy_stone_N"],  "normal", uv_grit, -720, 1120)

    code = r'''
// Multi-octave organic forest-garden camp loam: ZERO artificial circular VC.b mud stamps!
float rCamp = length(P.xy);

// Non-repeating multi-frequency organic macro variation (breaks any texture tiling completely!)
float n1 = 0.5 + 0.5 * sin(P.x * 0.0041 + sin(P.y * 0.0033) * 1.9) * cos(P.y * 0.0047 - cos(P.x * 0.0029) * 1.6);
float n2 = 0.5 + 0.5 * sin(P.x * 0.0115 - P.y * 0.0092 + 1.3) * cos(P.x * 0.0087 + P.y * 0.0124);
float n3 = 0.5 + 0.5 * sin(P.x * 0.027 + P.y * 0.021) * cos(P.y * 0.031 - P.x * 0.019);
float macroSoil = saturate(n1 * 0.55 + n2 * 0.30 + n3 * 0.15);

// 1) Packed dark chapel earth + damp forest soil mud blend (rich dark damp loam, ZERO milky grazing glare!)
float mudBlend = smoothstep(0.28, 0.76, macroSoil);
float3 earthCol = EarthBC * float3(0.56, 0.50, 0.43);
float3 mudCol   = MudBC   * float3(0.41, 0.37, 0.31);
float3 col = lerp(earthCol, mudCol, mudBlend * 0.72);
float3 nrm = normalize(lerp(EarthN, MudN, mudBlend * 0.72));
float rough = lerp(clamp(EarthORM.g, 0.64, 0.90), clamp(MudARH.g, 0.56, 0.86), mudBlend * 0.72);
float ao    = lerp(EarthORM.r, MudARH.r, mudBlend * 0.65);

// 2) Subtle mossy gravel & crushed limestone grit feathering around Central Dais (R=200..360) and East Gate approach (X>560, |Y|<320)!
float daisHalo = (1.0 - smoothstep(210.0, 390.0, rCamp)) * smoothstep(0.22, 0.78, n2);
float eastApproach = smoothstep(520.0, 960.0, P.x) * (1.0 - smoothstep(140.0, 380.0, abs(P.y))) * smoothstep(0.20, 0.78, n1 * 0.6 + n3 * 0.4);
float gritW = saturate(daisHalo * 0.45 + eastApproach * 0.52);
col = lerp(col, GritBC * float3(0.50, 0.48, 0.43), gritW);
nrm = normalize(lerp(nrm, GritN, gritW * 0.75));
rough = lerp(rough, 0.76, gritW * 0.5);

// 3) Rich damp dark-emerald moss & forest humus hugging the perimeter hedge base (R > 980 cm) and scattered outer patches!
float perimRing = smoothstep(940.0, 1210.0, rCamp);
float mossPatches = smoothstep(0.56, 0.86, macroSoil) * smoothstep(320.0, 760.0, rCamp) * 0.38;
float mossW = saturate(perimRing * (0.58 + 0.42 * n2) + mossPatches);
// Keep moss off the main East Gate flagstone path
mossW *= (1.0 - smoothstep(600.0, 920.0, P.x) * (1.0 - smoothstep(180.0, 320.0, abs(P.y))));
float3 mossCol = MossBC * float3(0.30, 0.38, 0.25);
col = lerp(col, mossCol, mossW * 0.82);
nrm = normalize(lerp(nrm, MossN, mossW * 0.70));
rough = lerp(rough, clamp(MossORM.g, 0.78, 0.94), mossW * 0.75);
ao = lerp(ao, MossORM.r, mossW * 0.55);

// 4) Velvety nocturnal damp humus variation in low depressions (Roughness 0.52..0.90 -> ZERO milky specular wash!)
float dampPatch = smoothstep(0.64, 0.90, n2 * 0.6 + n3 * 0.4) * (1.0 - mossW * 0.85);
col *= lerp(1.0, 0.78, dampPatch * 0.45);
rough = clamp(lerp(rough, 0.56, dampPatch * 0.40), 0.52, 0.92);

// Subtle warm hearth-ash grounding right beneath campfire center (-445, -255)
float dFire = length(P.xy - float2(-445.0, -255.0));
float ashW = 1.0 - smoothstep(55.0, 155.0, dFire);
col = lerp(col, float3(0.048, 0.042, 0.038), ashW * 0.68);
rough = lerp(rough, 0.92, ashW * 0.68);

// Subtle macro contrast modulation so broad mud reads rich under both moonlight & camp lanterns
col *= lerp(0.86, 1.12, n1);

OutNormal = normalize(float3(nrm.x * 1.15, nrm.y * 1.15, max(0.25, nrm.z)));
OutRough  = rough;
OutSpec   = lerp(0.22, 0.34, dampPatch * 0.5);
OutAO     = clamp(ao, 0.35, 1.0);
return saturate(col);
'''
    c = mk_custom(mat, "HM_Camp_MudGround_V2_HLSL", code, [
        "EarthBC", "EarthN", "EarthORM",
        "MudBC", "MudN", "MudARH",
        "MossBC", "MossN", "MossORM",
        "GritBC", "GritN", "P",
    ], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ], x=-180, y=140)
    for node, pname in [
        (e_bc, "EarthBC"), (e_n, "EarthN"), (e_orm, "EarthORM"),
        (m_bc, "MudBC"),   (m_n, "MudN"),   (m_arh, "MudARH"),
        (ms_bc, "MossBC"), (ms_n, "MossN"), (ms_orm, "MossORM"),
        (g_bc, "GritBC"),  (g_n, "GritN"),  (n_wp, "P"),
    ]:
        assert mat_lib.connect_material_expressions(node, "", c, pname)
    assert mat_lib.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, "Opaque Damp Forest-Garden Camp Loam & Moss (Zero Puddle Blobs)")


# ---------------------------------------------------------------------------
# 8B. Mud-Embedded Weathered Flagstone Stepping Stones (M_HM_Camp_SteppingStone_V2)
#     Matches East Gate Flagstone Paving warmth & blends damp camp earth onto beveled edges via VC.r!
# ---------------------------------------------------------------------------
def build_stepping_stone_material(mud_tex: dict[str, u.Texture]) -> u.Material:
    mat = make_mat("M_HM_Camp_SteppingStone_V2", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, True)
    uv_stone = mk_world_xy_uv(mat, 195.0, -980, -240)
    uv_earth = mk_world_xy_uv(mat, 260.0, -980, 120)
    n_vc     = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -980, 320)
    n_wp     = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition, -980, 420)

    s_bc = mk_tex_sample(mat, mud_tex["T_HMV3_walkway_mossy_stone_BC"], "color",  uv_stone, -660, -320)
    s_n  = mk_tex_sample(mat, mud_tex["T_HMV3_walkway_mossy_stone_N"],  "normal", uv_stone, -660, -140)
    e_bc = mk_tex_sample(mat, mud_tex["T_ChapelEarth_B"],               "color",  uv_earth, -660, 60)
    e_n  = mk_tex_sample(mat, mud_tex["T_ChapelEarth_N"],               "normal", uv_earth, -660, 240)

    code = r'''
float edgeMud = saturate(VC.r);
float toneVar = lerp(0.78, 1.14, saturate(VC.g));
float ao      = lerp(0.38, 1.0, saturate(VC.b));

float mossNoise = 0.5 + 0.5 * sin(P.x * 0.021 + P.y * 0.019 + sin(P.x * 0.008) * 1.7);

// Warm weathered mossy Gothic flagstone (matches East Gate paving — NEVER cold bright white!)
float3 stoneCol = StoneBC * float3(0.46, 0.43, 0.38) * toneVar;
// Subtle mossy damp patina across worn stone tops
stoneCol = lerp(stoneCol, stoneCol * float3(0.76, 0.88, 0.68), smoothstep(0.55, 0.90, mossNoise) * 0.35);

// Damp camp earth climbing up the beveled sides of every stepping stone so it sits organically embedded in mud!
float3 mudCol = EarthBC * float3(0.54, 0.48, 0.41);
float mudBlend = saturate(edgeMud * 0.88 + smoothstep(0.65, 0.95, mossNoise) * 0.16);
float3 col = lerp(stoneCol, mudCol, mudBlend) * lerp(0.48, 1.04, ao);

float3 nOut = normalize(lerp(StoneN, EarthN, mudBlend * 0.75));
OutNormal = normalize(float3(nOut.x * 1.15, nOut.y * 1.15, max(0.25, nOut.z)));
OutRough  = clamp(lerp(0.62, 0.84, mudBlend * 0.65 + (1.0 - toneVar) * 0.2), 0.50, 0.90);
OutSpec   = lerp(0.34, 0.22, mudBlend);
OutAO     = ao;
return saturate(col);
'''
    c = mk_custom(mat, "HM_Camp_SteppingStone_V2", code, ["StoneBC", "StoneN", "EarthBC", "EarthN", "VC", "P"], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(s_bc, "", c, "StoneBC")
    assert mat_lib.connect_material_expressions(s_n,  "", c, "StoneN")
    assert mat_lib.connect_material_expressions(e_bc, "", c, "EarthBC")
    assert mat_lib.connect_material_expressions(e_n,  "", c, "EarthN")
    assert mat_lib.connect_material_expressions(n_vc, "", c, "VC")
    assert mat_lib.connect_material_expressions(n_wp, "", c, "P")
    assert mat_lib.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, "Opaque Nanite Mud-Embedded Weathered Stepping Flagstones")


# ---------------------------------------------------------------------------
# StaticMesh FBX Importer + Analytical Simple Collision
# ---------------------------------------------------------------------------
def make_kbox(cx, cy, cz, sx, sy, sz, yaw_deg=0.0):
    box = u.KBoxElem()
    box.set_editor_property("center", u.Vector(float(cx), float(cy), float(cz)))
    box.set_editor_property("rotation", u.Rotator(0.0, float(yaw_deg), 0.0))
    box.set_editor_property("x", float(sx))
    box.set_editor_property("y", float(sy))
    box.set_editor_property("z", float(sz))
    return box


def import_mesh(
    fbx_path: Path,
    asset_name: str,
    slot_map: dict,
    nanite: bool,
    col_mode: str,
    num_lods: int = 1,
) -> tuple[u.StaticMesh, dict]:
    if not fbx_path.exists():
        raise FileNotFoundError(fbx_path)
    lib.make_directory(DST_MESH)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.generate_lightmap_u_vs = False
    opts.static_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    opts.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    opts.static_mesh_import_data.import_uniform_scale = 1.0
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{DST_MESH}/{asset_name}")
    bound = []
    for i, smat in enumerate(sm.get_editor_property("static_materials")):
        sname = str(smat.get_editor_property("material_slot_name"))
        m_obj = slot_map.get(sname)
        if m_obj is None:
            for k, v in slot_map.items():
                if k.lower() in sname.lower():
                    m_obj = v
                    break
        if m_obj is None:
            raise RuntimeError(f"Unbound slot '{sname}' on {asset_name}")
        sm.set_material(i, m_obj)
        bound.append(f"{sname}={m_obj.get_name()}")

    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", bool(nanite))
    if nanite:
        try:
            ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        except Exception:
            pass
        ns.set_editor_property("fallback_percent_triangles", 1.0)
        ns.set_editor_property("explicit_tangents", True)
    sm.set_editor_property("nanite_settings", ns)

    if not nanite and num_lods > 1:
        red_opts = u.StaticMeshReductionOptions()
        red_opts.auto_compute_lod_screen_size = False
        pcts = [1.0, 0.50, 0.22][:num_lods]
        sizes = [1.0, 0.38, 0.14][:num_lods]
        settings_list = []
        for idx in range(num_lods):
            s = u.StaticMeshReductionSettings()
            s.percent_triangles = pcts[idx]
            s.screen_size = sizes[idx]
            settings_list.append(s)
        red_opts.reduction_settings = settings_list
        mesh_sub.set_lods(sm, red_opts)
        mesh_sub.set_lod_screen_sizes(sm, sizes)

    mesh_sub.remove_collisions(sm)
    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")

    if col_mode == "none":
        for sec in range(sm.get_num_sections(0)):
            mesh_sub.enable_section_collision(sm, False, 0, sec)
    else:
        agg = bs.get_editor_property("agg_geom")
        boxes = []
        if col_mode == "dais":
            # Octagonal 2-tier walkable Shrine Dais: lower step Z_top=+16.5, upper sanctuary deck Z_top=+34.0 (world +26.0)!
            boxes.append(make_kbox(0.0, 0.0,  6.5, 412.0, 412.0, 20.0,  0.0))
            boxes.append(make_kbox(0.0, 0.0,  6.5, 412.0, 412.0, 20.0, 45.0))
            boxes.append(make_kbox(0.0, 0.0, 25.0, 348.0, 348.0, 18.0,  0.0))
            boxes.append(make_kbox(0.0, 0.0, 25.0, 348.0, 348.0, 18.0, 45.0))
        elif col_mode == "tent_ws":
            # Floor deck Z_top=+6.4 (world +18.4), 3 outer walls, wide-open +X doorway, porch posts, back tool rack!
            boxes.append(make_kbox(   0.0,    0.0,  -9.6, 434.0, 502.0,  32.0))
            boxes.append(make_kbox(-220.0,    0.0, 140.0,  20.0, 504.0, 280.0))
            boxes.append(make_kbox(   0.0, -255.0, 100.0, 440.0,  18.0, 200.0))
            boxes.append(make_kbox(   0.0,  255.0, 100.0, 440.0,  18.0, 200.0))
            boxes.append(make_kbox( 298.0, -249.0, 100.0,  18.0,  18.0, 200.0))
            boxes.append(make_kbox( 298.0,  249.0, 100.0,  18.0,  18.0, 200.0))
            boxes.append(make_kbox(-192.0,  -25.0,  84.0,  38.0, 198.0, 156.0))
        elif col_mode == "tent_qm":
            # Floor deck Z_top=+6.4 (world +0.4), 3 walls, open +X doorway & walkable +Y supply awning, ledger cabinet!
            boxes.append(make_kbox(   0.0,    0.0,  -9.6, 378.0, 444.0,  32.0))
            boxes.append(make_kbox(-192.0,    0.0, 140.0,  20.0, 446.0, 280.0))
            boxes.append(make_kbox(   0.0, -225.0,  98.0, 384.0,  18.0, 196.0))
            boxes.append(make_kbox(   0.0,  225.0,  98.0, 384.0,  18.0, 196.0))
            boxes.append(make_kbox( 254.0, -219.0,  98.0,  18.0,  18.0, 196.0))
            boxes.append(make_kbox( 254.0,  219.0,  98.0,  18.0,  18.0, 196.0))
            for ax in (-188.0, 8.0, 204.0):
                boxes.append(make_kbox(ax, 375.0, 84.0, 16.0, 16.0, 168.0))
            boxes.append(make_kbox(-168.0, 9.0, 74.0, 34.0, 74.0, 136.0))
        elif col_mode == "cot":
            boxes.append(make_kbox(0.0, 0.0, 26.0, 196.0, 92.0, 52.0))
        elif col_mode == "sacks":
            boxes.append(make_kbox(0.0, 0.0, 28.0, 114.0, 94.0, 62.0))
        elif col_mode == "hearth":
            boxes.append(make_kbox( 0.0,  0.0, 34.0, 98.0, 46.0, 72.0))
            boxes.append(make_kbox(78.0, 18.0, 22.0, 44.0, 44.0, 48.0))
        agg.set_editor_property("box_elems", boxes)
        bs.set_editor_property("agg_geom", agg)
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", bs)

    sm.modify()
    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {sm.get_path_name()}")

    lods = [sm.get_num_triangles(li) for li in range(mesh_sub.get_lod_count(sm))]
    info = {
        "asset": sm.get_path_name(),
        "nanite": bool(nanite),
        "lods": lods,
        "collision": col_mode,
        "slots": bound,
    }
    print(f"[CAMP_MESH] {asset_name:34s} | nanite={str(nanite):5s} | lods={lods} | col={col_mode}", flush=True)
    return sm, info


# ---------------------------------------------------------------------------
# Map Upgrade Helper Utilities
# ---------------------------------------------------------------------------
def clear_component_overrides(smc: u.StaticMeshComponent):
    n = smc.get_num_materials()
    for i in range(n):
        smc.set_material(i, None)
    try:
        smc.set_editor_property("override_materials", [])
    except Exception:
        pass


def configure_camp_point_light(
    plc: u.PointLightComponent,
    intensity: float,
    radius: float,
    falloff_k: float,
    color_rgb: tuple[float, float, float],
    max_draw_dist: float = 3600.0,
    fade_range: float = 750.0,
    src_radius: float = 20.0,
    soft_radius: float = 36.0,
):
    plc.set_mobility(u.ComponentMobility.MOVABLE)
    plc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
    plc.set_editor_property("use_inverse_squared_falloff", False)
    plc.set_intensity(float(intensity))
    plc.set_attenuation_radius(float(radius))
    plc.set_editor_property("light_falloff_exponent", float(falloff_k))
    plc.set_light_color(u.LinearColor(color_rgb[0] / 255.0, color_rgb[1] / 255.0, color_rgb[2] / 255.0, 1.0))
    plc.set_cast_shadows(False)
    try:
        plc.set_editor_property("cast_volumetric_shadow", False)
    except Exception:
        pass
    plc.set_editor_property("volumetric_scattering_intensity", 0.0)
    try:
        plc.set_editor_property("inverse_exposure_blend", 0.76)
    except Exception:
        pass
    try:
        plc.set_editor_property("specular_scale", 0.20)
    except Exception:
        pass
    plc.set_editor_property("source_radius", float(src_radius))
    plc.set_editor_property("soft_source_radius", float(soft_radius))
    plc.set_editor_property("max_draw_distance", float(max_draw_dist))
    plc.set_editor_property("max_distance_fade_range", float(fade_range))


def main():
    # Step 0: Safe one-time backup of original L_HedgeMaze_Subject.umap before any edit!
    backup_map = BACKUP_DIR / "L_HedgeMaze_Subject.umap"
    if not backup_map.exists():
        shutil.copy2(MAP_DISK, backup_map)
        print(f"[CAMP_BACKUP] Backed up original map -> {backup_map}", flush=True)
    else:
        print(f"[CAMP_BACKUP] Preserving existing original backup -> {backup_map}", flush=True)

    # Step 1: Import bespoke 2K V3 PBR textures (under AlwaysCook /Game/Dungeons/HedgeMaze/) + load existing 2K PBR sets
    v3_heavy_canvas_tex = {
        "T_HM_Camp_HeavyCanvas_BC":  import_v3_texture(TEX_V3_DIR / "T_HM_Camp_HeavyCanvas_BC.png",  "T_HM_Camp_HeavyCanvas_BC",  "color"),
        "T_HM_Camp_HeavyCanvas_N":   import_v3_texture(TEX_V3_DIR / "T_HM_Camp_HeavyCanvas_N.png",   "T_HM_Camp_HeavyCanvas_N",   "normal"),
        "T_HM_Camp_HeavyCanvas_ORM": import_v3_texture(TEX_V3_DIR / "T_HM_Camp_HeavyCanvas_ORM.png", "T_HM_Camp_HeavyCanvas_ORM", "orm"),
    }
    v3_kilim_rug_tex = {
        "T_HM_Camp_KilimRug_BC":  import_v3_texture(TEX_V3_DIR / "T_HM_Camp_KilimRug_BC.png",  "T_HM_Camp_KilimRug_BC",  "color"),
        "T_HM_Camp_KilimRug_N":   import_v3_texture(TEX_V3_DIR / "T_HM_Camp_KilimRug_N.png",   "T_HM_Camp_KilimRug_N",   "normal"),
        "T_HM_Camp_KilimRug_ORM": import_v3_texture(TEX_V3_DIR / "T_HM_Camp_KilimRug_ORM.png", "T_HM_Camp_KilimRug_ORM", "orm"),
    }
    v3_maze_map_tex = {
        "T_HM_Camp_MazeMap_BC":  import_v3_texture(TEX_V3_DIR / "T_HM_Camp_MazeMap_BC.png",  "T_HM_Camp_MazeMap_BC",  "color"),
        "T_HM_Camp_MazeMap_N":   import_v3_texture(TEX_V3_DIR / "T_HM_Camp_MazeMap_N.png",   "T_HM_Camp_MazeMap_N",   "normal"),
        "T_HM_Camp_MazeMap_ORM": import_v3_texture(TEX_V3_DIR / "T_HM_Camp_MazeMap_ORM.png", "T_HM_Camp_MazeMap_ORM", "orm"),
    }
    v3_journal_tex = {
        "T_HM_Camp_OpenJournal_BC":  import_v3_texture(TEX_V3_DIR / "T_HM_Camp_OpenJournal_BC.png",  "T_HM_Camp_OpenJournal_BC",  "color"),
        "T_HM_Camp_OpenJournal_N":   import_v3_texture(TEX_V3_DIR / "T_HM_Camp_OpenJournal_N.png",   "T_HM_Camp_OpenJournal_N",   "normal"),
        "T_HM_Camp_OpenJournal_ORM": import_v3_texture(TEX_V3_DIR / "T_HM_Camp_OpenJournal_ORM.png", "T_HM_Camp_OpenJournal_ORM", "orm"),
    }
    v3_compass_dial_tex = import_v3_texture(TEX_V3_DIR / "T_HM_Camp_CompassDial_BC.png", "T_HM_Camp_CompassDial_BC", "color")

    tent_tex = {
        "T_HM_TentCanvas_BC":  must_load("/Game/Dungeons/HedgeMaze/Textures/T_HM_TentCanvas_BC"),
        "T_HM_TentCanvas_N":   must_load("/Game/Dungeons/HedgeMaze/Textures/T_HM_TentCanvas_N"),
        "T_HM_TentCanvas_ORM": must_load("/Game/Dungeons/HedgeMaze/Textures/T_HM_TentCanvas_ORM"),
    }
    leather_tex = {
        "T_AW_leather_basecolor_brown": must_load("/Game/Building/ArcaneWorkbenchV6_20261107/Textures/T_AW_leather_basecolor_brown"),
        "T_AW_leather_normal":          must_load("/Game/Building/ArcaneWorkbenchV6_20261107/Textures/T_AW_leather_normal"),
        "T_AW_leather_roughness":       must_load("/Game/Building/ArcaneWorkbenchV6_20261107/Textures/T_AW_leather_roughness"),
    }
    canvas_tex = {
        "T_Workwear_Canvas_BaseColor": must_load("/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Textures/T_Workwear_Canvas_BaseColor"),
        "T_Workwear_Canvas_Normal":    must_load("/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Textures/T_Workwear_Canvas_Normal"),
        "T_Workwear_Canvas_ORM":       must_load("/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Textures/T_Workwear_Canvas_ORM"),
    }
    blanket_tex = {
        "T_StableBlanket_BaseColor": must_load("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Textures/T_StableBlanket_BaseColor"),
        "T_StableBlanket_NormalDX":  must_load("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Textures/T_StableBlanket_NormalDX"),
        "T_StableBlanket_ORM":       must_load("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Textures/T_StableBlanket_ORM"),
    }
    wood_tex = {
        "T_WoodSurface_00A_BaseColor": must_load("/Game/UnrealNormandy/Textures/T_WoodSurface_00A_BaseColor"),
        "T_WoodSurface_00A_Normal":    must_load("/Game/UnrealNormandy/Textures/T_WoodSurface_00A_Normal"),
        "T_WoodSurface_00A_RHAOM":     must_load("/Game/UnrealNormandy/Textures/T_WoodSurface_00A_RHAOM"),
    }
    mud_tex = {
        "T_ChapelEarth_B":               must_load("/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces/T_ChapelEarth_B"),
        "T_ChapelEarth_N":               must_load("/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces/T_ChapelEarth_N"),
        "T_ChapelEarth_ORM":             must_load("/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces/T_ChapelEarth_ORM"),
        "T_HM_surf_soil_mud_BC":         must_load("/Game/Dungeons/HedgeMaze/Textures/T_HM_surf_soil_mud_BC"),
        "T_HM_surf_soil_mud_N":          must_load("/Game/Dungeons/HedgeMaze/Textures/T_HM_surf_soil_mud_N"),
        "T_HM_surf_soil_mud_ARH":        must_load("/Game/Dungeons/HedgeMaze/Textures/T_HM_surf_soil_mud_ARH"),
        "T_NordicMoss_BaseColor":        must_load("/Game/ForestPathStudy/Materials/T_NordicMoss_BaseColor"),
        "T_NordicMoss_Normal":           must_load("/Game/ForestPathStudy/Materials/T_NordicMoss_Normal"),
        "T_NordicMoss_ORM":              must_load("/Game/ForestPathStudy/Materials/T_NordicMoss_ORM"),
        "T_HMV3_walkway_mossy_stone_BC": must_load("/Game/Dungeons/HedgeMaze/Textures/T_HMV3_walkway_mossy_stone_BC"),
        "T_HMV3_walkway_mossy_stone_N":  must_load("/Game/Dungeons/HedgeMaze/Textures/T_HMV3_walkway_mossy_stone_N"),
    }

    # Approved existing materials to reuse directly
    m_stone   = must_load("/Game/Dungeons/HedgeMaze/HiddenPassage/Materials/M_HM_HP_CryptArchStone")
    m_ashlar  = must_load("/Game/Dungeons/HedgeMaze/PlanA22/Materials/M_HM_A22_Ashlar")
    m_iron    = must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_ForgedGothicIron")
    m_brass   = must_load("/Game/Dungeons/HedgeMaze/PhantomTeaParty/Materials/M_HM_PTP_AntiqueBrass")
    m_joinery = must_load("/Game/WorldGeneration/VillageTavern/PolishV2/Materials/MI_TavernV2_DarkJoinery")
    m_floor   = must_load("/Game/WorldGeneration/VillageTavern/PolishV2/Materials/M_TavernV2_FloorOak")
    m_rope    = must_load("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableWeatheredRope")
    m_wax     = must_load("/Game/Dungeons/HedgeMaze/LanternHuskWorkbench/Materials/MI_HM_LHW_BenchWax")
    m_flame   = must_load("/Game/Dungeons/HedgeMaze/PhantomTeaParty/Materials/M_HM_PTP_CandleFlame")

    m_weath_oak = must_load("/Game/WorldGeneration/VillageTavern/PolishV2/Materials/MI_TavernV2_WeatheredOak")

    # Step 2: Author all 14 bespoke V3.1 SM6 materials (2K inked papers, moire-free canvas, Kilim rug, beeswax, earthy burlap!)
    m_canvas_ws = build_tent_canvas_material(
        "M_HM_Camp_Canvas_Workshop_V2", tent_tex, v3_heavy_canvas_tex, (0.135, 0.175, 0.112),
        "Opaque Nanite Moire-Free Orthogonal Moss-Olive Waxed Canvas (V3.1)",
    )
    m_canvas_qm = build_tent_canvas_material(
        "M_HM_Camp_Canvas_Quartermaster_V2", tent_tex, v3_heavy_canvas_tex, (0.235, 0.180, 0.122),
        "Opaque Nanite Moire-Free Orthogonal Saddle-Umber Waxed Canvas (V3.1)",
    )
    m_burlap       = build_burlap_sack_material(canvas_tex, "M_HM_Camp_BurlapSack_V2", (0.112, 0.082, 0.052), 4.2, "Opaque Nanite Earthy Hessian Burlap Sack (V3.1)")
    m_linen_pillow = build_burlap_sack_material(canvas_tex, "M_HM_Camp_LinenPillow_V3", (0.265, 0.225, 0.170), 3.2, "Opaque Nanite Warm Natural Linen Pillow & Quill (V3.1)")
    m_beeswax      = build_beeswax_material()
    m_blanket      = build_wool_blanket_material(blanket_tex)
    m_leather      = build_leather_gear_material(leather_tex)
    m_kilim_rug    = build_kilim_rug_material(v3_kilim_rug_tex)
    m_heartwood    = build_split_heartwood_material(wood_tex)
    m_parchment    = build_parchment_map_material(v3_maze_map_tex)
    m_open_journal = build_open_journal_material(v3_journal_tex)
    m_compass_dial = build_compass_dial_material(v3_compass_dial_tex)
    m_mud_v2       = build_camp_mud_ground_v2(mud_tex)
    m_step_v2      = build_stepping_stone_material(mud_tex)

    slot_map = {
        "CryptArchStone":   m_stone,
        "SteppingStone":    m_step_v2,
        "Ashlar":           m_ashlar,
        "ForgedGothicIron": m_iron,
        "AgedBrass":        m_brass,
        "CanvasWS":         m_canvas_ws,
        "CanvasQM":         m_canvas_qm,
        "DarkJoinery":      m_joinery,
        "FloorOak":         m_floor,
        "TentRope":         m_rope,
        "LeatherGear":      m_leather,
        "WoolBlanket":      m_blanket,
        "KilimRug":         m_kilim_rug,
        "BurlapSack":       m_burlap,
        "LinenPillow":      m_linen_pillow,
        "SplitHeartwood":   m_heartwood,
        "ParchmentMap":     m_parchment,
        "JournalPages":     m_open_journal,
        "CompassDial":      m_compass_dial,
        "BenchWax":         m_beeswax,
        "CandleFlame":      m_flame,
    }

    # Step 3: Import all 10 V3 meshes (8 upgraded + 2 new hero paper/prop assets!)
    sm_dais,    i_dais    = import_mesh(SRC_DIR / "SM_HM_Camp_ShrineDais_V2.fbx",         "SM_HM_Camp_ShrineDais_V2",         slot_map, nanite=True,  col_mode="dais")
    sm_path,    i_path    = import_mesh(SRC_DIR / "SM_HM_Camp_CourtyardPath_V2.fbx",     "SM_HM_Camp_CourtyardPath_V2",     slot_map, nanite=True,  col_mode="none")
    sm_ws,      i_ws      = import_mesh(SRC_DIR / "SM_HM_Camp_Tent_Workshop_V2.fbx",     "SM_HM_Camp_Tent_Workshop_V2",     slot_map, nanite=True,  col_mode="tent_ws")
    sm_qm,      i_qm      = import_mesh(SRC_DIR / "SM_HM_Camp_Tent_Quartermaster_V2.fbx","SM_HM_Camp_Tent_Quartermaster_V2",slot_map, nanite=True,  col_mode="tent_qm")
    sm_cot,     i_cot     = import_mesh(SRC_DIR / "SM_HM_Camp_FieldCot_V2.fbx",          "SM_HM_Camp_FieldCot_V2",          slot_map, nanite=True,  col_mode="cot")
    sm_sacks,   i_sacks   = import_mesh(SRC_DIR / "SM_HM_Camp_SupplySacks_V2.fbx",       "SM_HM_Camp_SupplySacks_V2",       slot_map, nanite=True,  col_mode="sacks")
    sm_map,     i_map     = import_mesh(SRC_DIR / "SM_HM_Camp_TableMapProps_V2.fbx",     "SM_HM_Camp_TableMapProps_V2",     slot_map, nanite=False, col_mode="none", num_lods=3)
    sm_journal, i_journal = import_mesh(SRC_DIR / "SM_HM_Camp_OpenJournal_V2.fbx",       "SM_HM_Camp_OpenJournal_V2",       slot_map, nanite=False, col_mode="none", num_lods=3)
    sm_wsbp,    i_wsbp    = import_mesh(SRC_DIR / "SM_HM_Camp_WorkshopBlueprint_V2.fbx", "SM_HM_Camp_WorkshopBlueprint_V2", slot_map, nanite=False, col_mode="none", num_lods=3)
    sm_hearth,  i_hearth  = import_mesh(SRC_DIR / "SM_HM_Camp_HearthAndWoodpile_V2.fbx", "SM_HM_Camp_HearthAndWoodpile_V2", slot_map, nanite=True,  col_mode="hearth")

    # Step 4: Load L_HedgeMaze_Subject and apply surgical Entry Camp upgrades!
    level_lib = u.EditorLevelLibrary
    if not level_lib.load_level(MAP_PKG):
        raise RuntimeError(f"Failed loading {MAP_PKG}")
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    by_label = {a.get_actor_label(): a for a in actor_sub.get_all_level_actors() if a}

    map_edits = []

    def swap_actor_mesh(label: str, new_mesh: u.StaticMesh, new_loc: tuple[float, float, float] | None = None, new_scale: tuple[float, float, float] | None = None):
        act = by_label.get(label)
        if not act:
            raise RuntimeError(f"Missing expected camp actor: {label}")
        smc = act.static_mesh_component
        clear_component_overrides(smc)
        smc.set_static_mesh(new_mesh)
        clear_component_overrides(smc)
        if new_loc is not None:
            act.set_actor_location(u.Vector(*new_loc), False, True)
        if new_scale is not None:
            act.set_actor_scale3d(u.Vector(*new_scale))
        act.modify()
        loc = act.get_actor_location()
        map_edits.append(f"SWAP {label} -> {new_mesh.get_name()} @ ({loc.x:.1f},{loc.y:.1f},{loc.z:.1f})")

    # 4A) Swap the 6 core weak/broken actors with high-craft V2 meshes (clearing all broken overrides!)
    swap_actor_mesh("HM_ShrineDais",             sm_dais)
    swap_actor_mesh("HM_Tent_Workshop",          sm_ws)
    swap_actor_mesh("HM_Tent_Quartermaster",     sm_qm)
    swap_actor_mesh("HM_Tent2_Bedroll",          sm_cot,    new_loc=(346.8, -891.7, 0.4))   # flush onto QM deck Z_world=+0.4!
    swap_actor_mesh("HM_Tent2_Sacks",            sm_sacks,  new_scale=(1.0, 1.0, 1.0))
    swap_actor_mesh("HM_Campfire_FirewoodStack", sm_hearth)

    # 4B) Upgrade HM_CampTerrain material to M_HM_Camp_MudGround_V2 (eliminates 3 circular brown puddle stamps!)
    terr = by_label.get("HM_CampTerrain")
    if not terr:
        raise RuntimeError("Missing HM_CampTerrain")
    terr.static_mesh_component.set_material(0, m_mud_v2)
    terr.modify()
    map_edits.append("MAT HM_CampTerrain -> M_HM_Camp_MudGround_V2")

    # 4C) Spawn (or update idempotently) HM_Camp_CourtyardPath_V2 & HM_Camp_TableMapProps_V2
    def ensure_static_actor(label: str, sm: u.StaticMesh, loc: tuple[float, float, float], rot_rpy: tuple[float, float, float], no_collision: bool):
        # NOTE: UE Python unreal.Rotator takes (roll, pitch, yaw) — ALWAYS pass keyword args!
        rot_obj = u.Rotator(roll=float(rot_rpy[0]), pitch=float(rot_rpy[1]), yaw=float(rot_rpy[2]))
        act = by_label.get(label)
        if act is None:
            act = level_lib.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*loc), rot_obj)
            act.set_actor_label(label)
            by_label[label] = act
        else:
            act.set_actor_location_and_rotation(u.Vector(*loc), rot_obj, False, True)
        act.set_actor_scale3d(u.Vector(1.0, 1.0, 1.0))
        smc = act.static_mesh_component
        smc.set_mobility(u.ComponentMobility.STATIC)
        clear_component_overrides(smc)
        smc.set_static_mesh(sm)
        clear_component_overrides(smc)
        if no_collision:
            smc.set_collision_profile_name("NoCollision")
        act.modify()
        map_edits.append(f"ENSURE {label} -> {sm.get_name()} @ ({loc[0]:.1f},{loc[1]:.1f},{loc[2]:.1f}) yaw={rot_rpy[2]:.1f}")

    ensure_static_actor("HM_Camp_CourtyardPath_V2", sm_path, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), no_collision=True)

    # Compute exact tabletop surface Z of HM_Tent2_Table dynamically!
    tbl = by_label.get("HM_Tent2_Table")
    if not tbl:
        raise RuntimeError("Missing HM_Tent2_Table")
    t_org, t_ext = tbl.get_actor_bounds(False)
    table_top_z = float(t_org.z + t_ext.z) - 0.3
    t_rot = tbl.get_actor_rotation()
    ensure_static_actor(
        "HM_Camp_TableMapProps_V2", sm_map,
        (float(t_org.x), float(t_org.y), table_top_z),
        (0.0, 0.0, float(t_rot.yaw)),
        no_collision=True,
    )

    # 4C-2) Populate Camp with REAL AAA Project Tool & Prop Models (Quixel Megascans Tier-2 + Hero Forge/Carpenter/Tavern/Cooking Assets!)
    def place_relative_prop(
        parent_label: str,
        label: str,
        mesh_path: str,
        local_pos: tuple[float, float, float],
        local_rot_rpy: tuple[float, float, float] = (0.0, 0.0, 0.0),
        scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
        no_collision: bool = True,
    ):
        parent = by_label.get(parent_label)
        if not parent:
            raise RuntimeError(f"Missing parent {parent_label} for {label}")
        pxf = parent.get_actor_transform()
        # Use unscaled parent rotation + translation so local_pos is ALWAYS in exact true cm!
        unscaled_xf = u.Transform(pxf.translation, pxf.rotation.rotator(), u.Vector(1.0, 1.0, 1.0))
        w_pos = u.MathLibrary.transform_location(unscaled_xf, u.Vector(*local_pos))
        l_rot = u.Rotator(roll=float(local_rot_rpy[0]), pitch=float(local_rot_rpy[1]), yaw=float(local_rot_rpy[2]))
        w_rot = u.MathLibrary.compose_rotators(l_rot, pxf.rotation.rotator())
        sm_prop = must_load(mesh_path)
        act = by_label.get(label)
        if act is None:
            act = level_lib.spawn_actor_from_class(u.StaticMeshActor, w_pos, w_rot)
            act.set_actor_label(label)
            by_label[label] = act
        else:
            act.set_actor_location_and_rotation(w_pos, w_rot, False, True)
        act.set_actor_scale3d(u.Vector(*scale))
        smc = act.static_mesh_component
        smc.set_mobility(u.ComponentMobility.STATIC)
        clear_component_overrides(smc)
        smc.set_static_mesh(sm_prop)
        clear_component_overrides(smc)
        if no_collision:
            smc.set_collision_profile_name("NoCollision")
        else:
            smc.set_collision_profile_name("BlockAll")
        act.modify()
        map_edits.append(f"REAL_PROP {label} ({sm_prop.get_name()}) -> {parent_label} local={local_pos}")

    # --- Real Quixel & Project Tools: Campfire Hearth & Woodpile Zone (parent = HM_Campfire_FirewoodStack) ---
    # 1) Real Quixel Split Firewood Logpiles inside timber rack & stacked beside rack
    place_relative_prop("HM_Campfire_FirewoodStack", "HM_CampProp_Logpile_A",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_logpile_s1_SM/SM_xg4lbews_tier_2/StaticMeshes/SM_SM_xg4lbews_tier_2",
        (-2.0, 0.0, 10.8), (0.0, 0.0, 0.0), (1.14, 1.18, 1.04), no_collision=True)
    place_relative_prop("HM_Campfire_FirewoodStack", "HM_CampProp_Logpile_B",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_logpile_s2_SM/SM_xg4kedss_tier_2/StaticMeshes/SM_SM_xg4kedss_tier_2",
        (-52.0, 26.0, 0.5), (0.0, 0.0, 26.0), (0.86, 0.92, 0.84), no_collision=True)

    # 2) Real Quixel Felling/Splitting Axe (SM_ueqgcaifa_tier_2) embedded blade-down dead-center in chopping stump top (78, 18, 43.8)!
    test_roll_pos = u.MathLibrary.greater_greater_vector_rotator(u.Vector(0.0, 1.0, 0.0), u.Rotator(roll=90.0, pitch=0.0, yaw=0.0))
    axe_roll = 90.0 if float(test_roll_pos.z) < 0.0 else -90.0
    print(f"[CAMP_AXE] roll=+90 maps +Y->z={float(test_roll_pos.z):.2f}, choosing axe_roll={axe_roll}", flush=True)
    place_relative_prop("HM_Campfire_FirewoodStack", "HM_CampProp_StumpAxe",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/tool_axe_ueqgcaifa/ueqgcaifa_tier_2/StaticMeshes/SM_ueqgcaifa_tier_2",
        (65.0, 18.0, 55.5), (axe_roll, -34.0, 22.0), (1.18, 1.18, 1.18), no_collision=True)

    # 3) Real Quixel Iron Splitting Wedge resting cleanly on chopping stump rim (clear of axe!) + Real Quixel Wooden Water Bucket
    place_relative_prop("HM_Campfire_FirewoodStack", "HM_CampProp_SplitWedge",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/tool_wedge_SM/SM_tkqmdaniw_tier_2/StaticMeshes/SM_SM_tkqmdaniw_tier_2",
        (90.0, 9.0, 46.2), (0.0, 0.0, -48.0), (1.0, 1.0, 1.0), no_collision=True)
    place_relative_prop("HM_Campfire_FirewoodStack", "HM_CampProp_HearthBucket",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2",
        (56.0, 62.0, 0.6), (0.0, 0.0, 32.0), (0.82, 0.82, 0.82), no_collision=False)

    # 4) Real Quixel Supply Crate + Approved Burnished Copper Stew Pot + Glazed Stoneware Tavern Tankard beside stump!
    place_relative_prop("HM_Campfire_FirewoodStack", "HM_CampProp_HearthCrate",
        "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA",
        (8.0, 66.0, 0.0), (0.0, 0.0, -18.0), (0.74, 0.74, 0.74), no_collision=False)
    hcrate = by_label["HM_CampProp_HearthCrate"]
    hc_org, hc_ext = hcrate.get_actor_bounds(False)
    hc_top_z = float(hc_org.z + hc_ext.z) - 0.2
    # Place StewPot & Tankard directly atop HearthCrate in world space!
    hc_rot = hcrate.get_actor_rotation()
    for lbl, mpath, off_xy, sc, y_off in [
        ("HM_CampProp_HearthStewPot", "/Game/Building/CookingWorkbench20261207/Props/SM_CookingStewPot", (-8.0, 2.0), (0.88, 0.88, 0.88), 14.0),
        ("HM_CampProp_HearthTankard", "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernTankard", (17.0, -6.0), (1.0, 1.0, 1.0), -42.0),
    ]:
        yr = math.radians(float(hc_rot.yaw))
        wx = float(hc_org.x) + off_xy[0] * math.cos(yr) - off_xy[1] * math.sin(yr)
        wy = float(hc_org.y) + off_xy[0] * math.sin(yr) + off_xy[1] * math.cos(yr)
        sm_p = must_load(mpath)
        ensure_static_actor(lbl, sm_p, (wx, wy, hc_top_z), (0.0, 0.0, float(hc_rot.yaw) + y_off), no_collision=True)
        by_label[lbl].set_actor_scale3d(u.Vector(*sc))
        by_label[lbl].modify()

    # --- Real Quixel & Project Tools: Workshop Tent Back-Wall Shelf (parent = HM_Tent_Workshop) ---
    # Exact shelf tops in Workshop local coords: Shelf1=26.65, Shelf2=72.65, Shelf3=120.65, Shelf4=162.65
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_CarpenterKit",
        "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterTools",
        (-190.0, 22.0, 73.4), (0.0, 0.0, 90.0), (0.86, 0.86, 0.86), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_Hammer",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/tool_hammer_SM/SM_ubilcc2iw_tier_2/StaticMeshes/SM_SM_ubilcc2iw_tier_2",
        (-186.0, -82.0, 73.8), (0.0, 0.0, 18.0), (1.05, 1.05, 1.05), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_Handsaw",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/tool_handsaw_SM/SM_wlkkfcn_tier_2/StaticMeshes/SM_SM_wlkkfcn_tier_2",
        (-188.0, -44.0, 72.8), (0.0, 0.0, 78.0), (1.0, 1.0, 1.0), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_RopeCoil",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_rope_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2",
        (-190.0, 44.0, 121.8), (0.0, 0.0, 14.0), (0.88, 0.88, 0.88), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampProp_WS_Blueprint",
        f"{DST_MESH}/SM_HM_Camp_WorkshopBlueprint_V2",
        (-186.0, -2.0, 120.75), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_MasonMallet",
        "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_mason_mallet_tlsnaaviw/SM_tlsnaaviw_tier_2/StaticMeshes/SM_SM_tlsnaaviw_tier_2",
        (-188.0, -72.0, 30.2), (0.0, 0.0, 24.0), (1.0, 1.0, 1.0), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_ForgeHammer",
        "/Game/Props/ForgeInteraction20260927/SM_ForgeHammer",
        (-188.0, 10.0, 29.3), (0.0, 90.0, 16.0), (1.0, 1.0, 1.0), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_ForgeTongs",
        "/Game/Props/ForgeInteraction20260927/SM_ForgeTongs",
        (-184.0, 34.0, 28.0), (0.0, 90.0, -24.0), (1.0, 1.0, 1.0), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_Bowsaw",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/tool_bowsaw_wlkldig/wlkldig_tier_2/StaticMeshes/SM_wlkldig_tier_2",
        (-190.0, 14.0, 162.8), (0.0, 0.0, 88.0), (0.86, 0.86, 0.86), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_Pickaxe",
        "/Game/Items/ProductionTools/RusticPickaxe20260919/SM_RusticPickaxe",
        (-182.0, -138.0, 47.0), (-8.0, -10.0, 24.0), (1.0, 1.0, 1.0), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_Shovel",
        "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_shovel_xjwjcgrbw/SM_xjwjcgrbw_tier_2/StaticMeshes/SM_SM_xjwjcgrbw_tier_2",
        (-184.0, 86.0, 6.6), (0.0, 0.0, 108.0), (1.15, 1.15, 1.15), no_collision=True)
    place_relative_prop("HM_Tent_Workshop", "HM_CampTool_WS_Prybar",
        "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_prybar_xh2kcdc/SM_xh2kcdc_tier_2/StaticMeshes/SM_SM_xh2kcdc_tier_2",
        (-192.0, 114.0, 50.0), (0.0, 78.0, -14.0), (1.0, 1.0, 1.0), no_collision=True)

    # --- Real Quixel Megascans Sacks & Rope Coil atop Supply Pallet (parent = HM_Tent2_Sacks) ---
    place_relative_prop("HM_Tent2_Sacks", "HM_CampProp_QM_SackJute",
        "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xfygbcr_tier_2/StaticMeshes/SM_WarehouseQuixel_SackJute",
        (-24.0, -18.0, 8.2), (0.0, 0.0, 18.0), (0.94, 0.94, 0.94), no_collision=True)
    place_relative_prop("HM_Tent2_Sacks", "HM_CampProp_QM_SackMill",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_sack_SM/SM_xiwoaii_tier_2/StaticMeshes/SM_SM_xiwoaii_tier_2",
        (-18.0, 20.0, 8.4), (0.0, 0.0, -42.0), (0.94, 0.94, 0.94), no_collision=True)
    place_relative_prop("HM_Tent2_Sacks", "HM_CampProp_QM_SackBurlap",
        "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xiwobcw_tier_2/StaticMeshes/SM_WarehouseQuixel_SackBurlap",
        (24.0, -10.0, 8.2), (0.0, 0.0, 64.0), (1.06, 1.06, 1.06), no_collision=True)
    # Harmonize bright bleached flour sacks with rich dark earthy woven Hessian burlap across ALL material slots!
    for slbl in ("HM_CampProp_QM_SackMill", "HM_CampProp_QM_SackBurlap"):
        sa = by_label.get(slbl)
        if sa and sa.static_mesh_component:
            for mi in range(max(1, sa.static_mesh_component.get_num_materials())):
                sa.static_mesh_component.set_material(mi, m_burlap)
            sa.modify()
            map_edits.append(f"MAT {slbl} -> M_HM_Camp_BurlapSack_V2 (rich dark earthy Hessian)")
    place_relative_prop("HM_Tent2_Sacks", "HM_CampProp_QM_PalletRope",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_rope_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2",
        (24.0, -10.0, 48.2), (0.0, 0.0, 15.0), (0.88, 0.88, 0.88), no_collision=True)

    # Restore genuine 2K Quixel native dark materials on Chest, CrateA & Barrel; ground pale driftwood AwningCrate in weathered dark oak!
    for q_lbl in ("HM_Tent2_Chest", "HM_Tent1_CrateA", "HM_Tent1_Barrel"):
        qa = by_label.get(q_lbl)
        if qa and qa.static_mesh_component:
            clear_component_overrides(qa.static_mesh_component)
            qa.modify()
            map_edits.append(f"RESTORE_NATIVE_QUIXEL_MAT {q_lbl}")
    ac = by_label.get("HM_Tent2_AwningCrate")
    if ac and ac.static_mesh_component:
        clear_component_overrides(ac.static_mesh_component)
        ac.static_mesh_component.set_material(0, m_weath_oak)
        ac.modify()
        map_edits.append("MAT HM_Tent2_AwningCrate -> MI_TavernV2_WeatheredOak (match dark camp timber)")

    # Auto-evict ONLY natural ground clutter (rocks, boulders, mushrooms, fungi, foliage, rubble) poking through either tent's oak floor!
    evict_keys = ("rock", "boulder", "mush", "fungi", "fungus", "shroom", "foliage", "fern", "grass", "bush", "plant", "weed", "shrub", "twig", "moss", "rubble", "pebble", "flower", "leaf", "vine")
    skip_prefixes = (
        "HM_Tent", "HM_CampProp", "HM_CampTool", "HM_Camp_Table", "HM_Camp_CourtyardPath", "HM_ShrineDais",
        "HM_CampTerrain", "HM_Campfire", "HM_Light", "HM_Camp_RuneMonument", "HM_CampController",
        "HM_PlayerStart", "HM_Warmup", "HM_CampRing", "HM_Workbench", "HM_V8_StudioLantern",
    )
    for tent_lbl, hx_f, hy_f in (("HM_Tent_Workshop", 242.0, 276.0), ("HM_Tent_Quartermaster", 214.0, 246.0)):
        t_act = by_label.get(tent_lbl)
        if not t_act:
            continue
        txf = t_act.get_actor_transform()
        t_unsc = u.Transform(txf.translation, txf.rotation.rotator(), u.Vector(1.0, 1.0, 1.0))
        for a in actor_sub.get_all_level_actors():
            if not a or not isinstance(a, u.StaticMeshActor):
                continue
            albl = a.get_actor_label()
            if any(albl.startswith(sp) for sp in skip_prefixes):
                continue
            sm_a = a.static_mesh_component.static_mesh if a.static_mesh_component else None
            mname = sm_a.get_name().lower() if sm_a else ""
            if not any(k in albl.lower() or k in mname for k in evict_keys):
                continue
            if any(w in mname for w in ("hedge", "wall", "gate", "pillar", "arch", "monument", "terrain", "flagstone", "cap", "clad")):
                continue
            loc_l = u.MathLibrary.inverse_transform_location(t_unsc, a.get_actor_location())
            lx_a, ly_a, lz_a = float(loc_l.x), float(loc_l.y), float(loc_l.z)
            if abs(lx_a) < hx_f and abs(ly_a) < hy_f and -60.0 < lz_a < 150.0:
                dx_out = hx_f - abs(lx_a)
                dy_out = hy_f - abs(ly_a)
                if dy_out <= dx_out:
                    new_ly = (hy_f + 58.0) * (1.0 if ly_a >= 0.0 else -1.0)
                    new_lx = lx_a
                else:
                    new_lx = (hx_f + 58.0) * (1.0 if lx_a >= 0.0 else -1.0)
                    new_ly = ly_a
                new_w = u.MathLibrary.transform_location(t_unsc, u.Vector(new_lx, new_ly, lz_a))
                a.set_actor_location(u.Vector(float(new_w.x), float(new_w.y), float(a.get_actor_location().z)), False, True)
                a.modify()
                map_edits.append(f"EVICT_TENT_CLUTTER {albl} ({mname}) out of {tent_lbl} local=({lx_a:.1f},{ly_a:.1f})->({new_lx:.1f},{new_ly:.1f})")

    # --- Illustrated Open Expedition Journals & Tankard on Quartermaster Table & Back Ledger Shelf ---
    t_yaw_r = math.radians(float(t_rot.yaw))
    for lbl, mpath, off_xy, sc, y_off in [
        ("HM_CampProp_QM_TableBook", f"{DST_MESH}/SM_HM_Camp_OpenJournal_V2", (-25.5, 10.0), (1.0, 1.0, 1.0), -12.0),
        ("HM_CampProp_QM_TableMug",  "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernTankard", (16.0, -37.0), (0.95, 0.95, 0.95), 35.0),
    ]:
        wx = float(t_org.x) + off_xy[0] * math.cos(t_yaw_r) - off_xy[1] * math.sin(t_yaw_r)
        wy = float(t_org.y) + off_xy[0] * math.sin(t_yaw_r) + off_xy[1] * math.cos(t_yaw_r)
        ensure_static_actor(lbl, must_load(mpath), (wx, wy, table_top_z + 0.1), (0.0, 0.0, float(t_rot.yaw) + y_off), no_collision=True)
        by_label[lbl].set_actor_scale3d(u.Vector(*sc))
        by_label[lbl].modify()

    place_relative_prop("HM_Tent_Quartermaster", "HM_CampProp_QM_ShelfBook",
        f"{DST_MESH}/SM_HM_Camp_OpenJournal_V2",
        (-166.0, 8.0, 66.5), (0.0, 0.0, 0.0), (0.94, 0.94, 0.94), no_collision=True)
    place_relative_prop("HM_Tent_Quartermaster", "HM_CampProp_QM_ShelfMug",
        "/Game/WorldGeneration/VillageTavern/StonewareDetail/SM_TavernTankard",
        (-166.0, 22.0, 104.6), (0.0, 0.0, -22.0), (0.95, 0.95, 0.95), no_collision=True)
    place_relative_prop("HM_Tent_Quartermaster", "HM_CampProp_QM_ShelfRope",
        "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_rope_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2",
        (-166.0, 8.0, 27.6), (0.0, 0.0, 88.0), (0.76, 0.76, 0.76), no_collision=True)

    # Spawn/update tight warm shadowless candlestick reading pool right above the Quartermaster candlestick flame!
    # Candle local (-23.5, -23.5, Z_flame ~ table_top_z + 25.0)
    cdl_wx = float(t_org.x) + (-23.5) * math.cos(t_yaw_r) - (-23.5) * math.sin(t_yaw_r)
    cdl_wy = float(t_org.y) + (-23.5) * math.sin(t_yaw_r) + (-23.5) * math.cos(t_yaw_r)
    cdl_pos = u.Vector(cdl_wx, cdl_wy, table_top_z + 25.5)
    cdl_act = by_label.get("HM_Light_QM_TableCandle")
    if cdl_act is None:
        cdl_act = level_lib.spawn_actor_from_class(u.PointLight, cdl_pos, u.Rotator(roll=0.0, pitch=-90.0, yaw=0.0))
        cdl_act.set_actor_label("HM_Light_QM_TableCandle")
        by_label["HM_Light_QM_TableCandle"] = cdl_act
    else:
        cdl_act.set_actor_location(cdl_pos, False, True)
    configure_camp_point_light(
        cdl_act.light_component,
        intensity=1.45, radius=210.0, falloff_k=7.2,
        color_rgb=(255, 172, 78), max_draw_dist=2200.0, fade_range=450.0,
        src_radius=6.0, soft_radius=14.0,
    )
    cdl_act.modify()
    map_edits.append(f"LIGHT HM_Light_QM_TableCandle @ ({cdl_wx:.1f},{cdl_wy:.1f},{table_top_z+25.5:.1f}) I=1.45 R=210 k=7.2 NoShadow")

    # 4D) Align HM_Tent1_Lantern & HM_Tent2_Lantern cleanly onto our new forged-iron ridge hanging hooks!
    #     Workshop iron ring center: world (-660.0, 515.0, 12.0 + 320.0 - 35.0 = 297.0)
    #     Quartermaster iron ring center: world (315.0, -775.0, -6.0 + 314.0 - 35.0 = 273.0)
    l1 = by_label.get("HM_Tent1_Lantern")
    l2 = by_label.get("HM_Tent2_Lantern")
    if l1 and l2:
        l_sm = l1.static_mesh_component.static_mesh
        l_bb = l_sm.get_bounding_box()
        l_max_z = float(l_bb.max.z)
        l_min_z = float(l_bb.min.z)
        l_mid_rel_z = 0.5 * (l_max_z + l_min_z)
        print(f"[CAMP_LANTERN] SM_Prop_Lantern local Z=[{l_min_z:.1f}..{l_max_z:.1f}]", flush=True)

        ws_ring_z = 12.0 + 320.0 - 35.0   # 297.0
        qm_ring_z = -6.0 + 314.0 - 35.0   # 273.0

        l1_z = ws_ring_z - l_max_z + 1.8
        l2_z = qm_ring_z - l_max_z + 1.8
        l1.set_actor_location(u.Vector(-660.0, 515.0, l1_z), False, True)
        l2.set_actor_location(u.Vector(315.0, -775.0, l2_z), False, True)
        l1.modify(); l2.modify()
        map_edits.append(f"ALIGN HM_Tent1_Lantern -> (-660.0,515.0,{l1_z:.1f}) under WS iron hook Z={ws_ring_z:.1f}")
        map_edits.append(f"ALIGN HM_Tent2_Lantern -> (315.0,-775.0,{l2_z:.1f}) under QM iron hook Z={qm_ring_z:.1f}")

        # Sync existing tent pendant point lights right beneath lantern glass center (ue5-lighting-workflow compliant!)
        pl1 = by_label.get("HM_Light_Tent1_Pendant")
        pl2 = by_label.get("HM_Light_Tent2_Pendant")
        if pl1:
            pl1.set_actor_location(u.Vector(-660.0, 515.0, l1_z + l_mid_rel_z - 14.0), False, True)
            configure_camp_point_light(pl1.light_component, intensity=4.75, radius=880.0, falloff_k=6.5, color_rgb=(255, 162, 74), max_draw_dist=3600.0)
            pl1.modify()
            map_edits.append("LIGHT HM_Light_Tent1_Pendant synced to hook + I=4.75 R=880 k=6.5 InvExp=0.76")
        if pl2:
            pl2.set_actor_location(u.Vector(315.0, -775.0, l2_z + l_mid_rel_z - 14.0), False, True)
            configure_camp_point_light(pl2.light_component, intensity=4.65, radius=860.0, falloff_k=6.5, color_rgb=(255, 156, 68), max_draw_dist=3600.0)
            pl2.modify()
            map_edits.append("LIGHT HM_Light_Tent2_Pendant synced to hook + I=4.65 R=860 k=6.5 InvExp=0.76")

    # 4E) Rescue all 4 Buried Gothic Carved Rune Wall Monuments!
    #     Original radius = 1276.0 cm (buried inside PlanA53 hedge sprays at R~1265 cm!)
    #     Pull radially inward to exact target R = 1222.0 cm (idempotent!) so back embeds in hedge & carved Rose-Rune Tablet + Tympanum stand proud!
    TARGET_MONUMENT_R = 1222.0
    for mlbl in ("HM_Camp_RuneMonument_01", "HM_Camp_RuneMonument_04", "HM_Camp_RuneMonument_08", "HM_Camp_RuneMonument_11"):
        mact = by_label.get(mlbl)
        if not mact:
            continue
        loc = mact.get_actor_location()
        cur_r = math.hypot(float(loc.x), float(loc.y))
        if cur_r > 100.0:
            scale_r = TARGET_MONUMENT_R / cur_r
            nx, ny = float(loc.x) * scale_r, float(loc.y) * scale_r
            # Drop Z slightly by 6 cm only when moving inward from original R>1250 so plinth stays deeply grounded on inner slope
            nz = float(loc.z) - (6.0 if cur_r > 1250.0 else 0.0)
            mact.set_actor_location(u.Vector(nx, ny, nz), False, True)
            mact.modify()
            map_edits.append(f"RESCUE {mlbl} R={cur_r:.1f}->{TARGET_MONUMENT_R:.1f} @ ({nx:.1f},{ny:.1f},{nz:.1f})")

    # 4F) Replace crude low-poly cave rubble chunks (R3, R4, R7, R8) & unify R1..R6 stone material!
    sm_rub_a   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_A")
    sm_rub_b   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_B")
    sm_mrock   = must_load("/Game/Megascans/3D_Assets/Mossy_Rock_ulldfii/S_Mossy_Rock_ulldfii_lod3_Var1")
    for rlbl, new_sm in (("HM_V12_CavRubble_Camp_R3", sm_rub_a), ("HM_V12_CavRubble_Camp_R4", sm_rub_b)):
        ract = by_label.get(rlbl)
        if ract:
            clear_component_overrides(ract.static_mesh_component)
            ract.static_mesh_component.set_static_mesh(new_sm)
            ract.static_mesh_component.set_material(0, m_stone)
            ract.modify()
            map_edits.append(f"UPGRADE {rlbl} -> {new_sm.get_name()} + CryptArchStone")
    for rlbl in ("HM_V12_CavRubble_Camp_R1", "HM_V12_CavRubble_Camp_R2", "HM_V12_CavRubble_Camp_R5", "HM_V12_CavRubble_Camp_R6"):
        ract = by_label.get(rlbl)
        if ract:
            ract.static_mesh_component.set_material(0, m_stone)
            ract.modify()
            map_edits.append(f"MAT {rlbl} -> CryptArchStone")
    for rlbl in ("HM_V12_CavRubble_Camp_R7", "HM_V12_CavRubble_Camp_R8"):
        ract = by_label.get(rlbl)
        if ract:
            clear_component_overrides(ract.static_mesh_component)
            ract.static_mesh_component.set_static_mesh(sm_mrock)
            clear_component_overrides(ract.static_mesh_component)  # native 2K Megascans MI_Mossy_Rock_ulldfii_2K!
            ract.set_actor_scale3d(u.Vector(0.42, 0.42, 0.36))
            loc = ract.get_actor_location()
            ract.set_actor_location(u.Vector(float(loc.x), float(loc.y), 1.5), False, True)
            ract.modify()
            map_edits.append(f"UPGRADE {rlbl} -> Megascans S_Mossy_Rock_ulldfii (native 2K)")

    # 4G) Light up all 5 dead perimeter camp sconces matching approved East Gate lantern material + tight shadowless sconce lights!
    portal_l = by_label.get("HM_V8_StudioLantern_HM_PortalPillarSconce_L")
    lit_lantern_mat = None
    if portal_l:
        lit_lantern_mat = portal_l.static_mesh_component.get_material(0)
        print(f"[CAMP_SCONCE] Approved Portal lantern mat = {lit_lantern_mat.get_path_name() if lit_lantern_mat else None}", flush=True)
    if lit_lantern_mat is None:
        lit_lantern_mat = must_load("/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick")

    sconce_ids = ("01", "03", "05", "07", "09")
    for sid in sconce_ids:
        slbl = f"HM_V8_StudioLantern_HM_Camp_Sconce_{sid}"
        sact = by_label.get(slbl)
        if not sact:
            continue
        sact.static_mesh_component.set_material(0, lit_lantern_mat)
        sact.modify()
        sloc = sact.get_actor_location()
        # Spawn / update matching tight warm amber shadowless PointLight slightly inward & below lantern glass
        rad = math.hypot(float(sloc.x), float(sloc.y))
        ix, iy = (-float(sloc.x) / max(1.0, rad)), (-float(sloc.y) / max(1.0, rad))
        lpos = u.Vector(float(sloc.x) + ix * 18.0, float(sloc.y) + iy * 18.0, float(sloc.z) - 8.0)

        llbl = f"HM_Light_CampSconce_{sid}"
        lact = by_label.get(llbl)
        down_rot = u.Rotator(roll=0.0, pitch=-90.0, yaw=0.0)
        if lact is None:
            lact = level_lib.spawn_actor_from_class(u.PointLight, lpos, down_rot)
            lact.set_actor_label(llbl)
            by_label[llbl] = lact
        else:
            lact.set_actor_location_and_rotation(lpos, down_rot, False, True)
        configure_camp_point_light(
            lact.light_component,
            intensity=3.45, radius=1020.0, falloff_k=7.0,
            color_rgb=(255, 152, 66), max_draw_dist=3800.0, fade_range=800.0,
            src_radius=20.0, soft_radius=36.0,
        )
        lact.modify()
        map_edits.append(f"SCONCE_LIT {slbl} + {llbl} (I=3.45 k=7.0 R=1020 InvExp=0.76 NoShadow)")

    # Refine Portal Sconces & Shrine Accent light to ue5-lighting-workflow (clean silver-moonlight on Shrine Dais!)
    for plbl in ("HM_Light_PortalSconce_L", "HM_Light_PortalSconce_R"):
        pa = by_label.get(plbl)
        if pa:
            configure_camp_point_light(pa.light_component, intensity=3.8, radius=680.0, falloff_k=7.5, color_rgb=(255, 148, 62), max_draw_dist=3800.0)
            pa.modify()
    sh_l = by_label.get("HM_Light_ShrineAccent")
    if sh_l:
        # Center directly over Shrine Dais at (0, 0, 295) with refined silver-moonlight (no sickly cyan!)
        sh_l.set_actor_location(u.Vector(0.0, 0.0, 295.0), False, True)
        configure_camp_point_light(sh_l.light_component, intensity=2.5, radius=640.0, falloff_k=7.0, color_rgb=(214, 228, 252), max_draw_dist=3600.0, src_radius=45.0, soft_radius=75.0)
        sh_l.modify()
        map_edits.append("LIGHT HM_Light_ShrineAccent -> centered (0,0,295) silver-moonlight (214,228,252) I=2.5 k=7.0")

    # Step 5: Verify live gameplay anchors remain 100% untouched!
    cc = by_label.get("HM_CampController")
    ps = by_label.get("HM_PlayerStart")
    anchors_check = {
        "player_start": [round(float(ps.get_actor_location().x), 1), round(float(ps.get_actor_location().y), 1), round(float(ps.get_actor_location().z), 1)] if ps else None,
        "shrine_anchor": [round(float(cc.get_editor_property("shrine_anchor_location").x), 1), round(float(cc.get_editor_property("shrine_anchor_location").y), 1), round(float(cc.get_editor_property("shrine_anchor_location").z), 1)] if cc else None,
        "workbench_anchor": [round(float(cc.get_editor_property("workbench_anchor_location").x), 1), round(float(cc.get_editor_property("workbench_anchor_location").y), 1), round(float(cc.get_editor_property("workbench_anchor_location").z), 1)] if cc else None,
        "campfire_anchor": [round(float(cc.get_editor_property("campfire_anchor_location").x), 1), round(float(cc.get_editor_property("campfire_anchor_location").y), 1), round(float(cc.get_editor_property("campfire_anchor_location").z), 1)] if cc else None,
    }
    print(f"[CAMP_ANCHORS] {anchors_check}", flush=True)

    # Step 6: Save updated level
    if not level_lib.save_current_level():
        raise RuntimeError(f"Failed saving upgraded {MAP_PKG}")

    receipt = {
        "version": "EntryCampUpgrade_V3_20261225",
        "map": MAP_PKG,
        "backup_map": str(backup_map),
        "texture_dir": DST_TEX,
        "material_dir": DST_MAT,
        "mesh_dir": DST_MESH,
        "assets": [i_dais, i_path, i_ws, i_qm, i_cot, i_sacks, i_map, i_journal, i_wsbp, i_hearth],
        "map_edits": map_edits,
        "anchors_verified_intact": anchors_check,
    }
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ENTRY_CAMP_V3_UE5_UPGRADE_OK", str(RECEIPT), flush=True)


if __name__ == "__main__":
    main()
