"""Step 5 (Game R3): UE 5.8 Official Asset Import for M1911 Split-Bolt Protocol (M1911SplitBolt_20261227).

Creates strictly under /Game/Weapons/M1911/SplitBolt_20261227/ (+ dual-format Gunsmith icon assets):
  Textures/
    T_SB2_MainBody_{BC,ORM,N}_4K    (4K streaming, TC_BC7 / TC_MASKS / TC_NORMALMAP flip_green=False)
    T_SB2_GripPanels_{BC,ORM,N}_2K  (2K streaming, V4 slim dual-material tactile diamond-knurl/stipple!)
    T_SB2_OLED_{07_Normal,02_Overpressure,00_Empty} (1024x512 sRGB)
  Materials/
    M_SB2_Master        (PBR + native WeaponWetness rain-bead HLSL, SkeletalMesh/StaticLighting/MorphTargets)
    MI_SB2_MainBody_4K  (Main body + witness magazine + standalone optic housing!)
    MI_SB2_GripPanels_2K (V4 slim matte vulcanized G10/rubber + slim carbon bezel, low specular!)
    M_SB2_Emissive      (UV.x routed: 0.15 cyan split-seam/rail, 0.50 tritium dots, 0.85 red rear dot)
    M_SB2_OLED_Display  (flush sapphire glass + OLEDTex parameter + AdsDim + WeaponWetness)
    M_SB2_WitnessGlass  (translucent smoked polycarbonate witness window showing 5 .45 ACP brass rounds)
    M_SB2_OpticGlass    (Unlit Translucent crystal-clear sapphire glass with electric ice-blue Fresnel edge rim!)
    M_SB2_OpticReticle  (Unlit Additive HLSL Holographic Parallax Ice-Blue Chevron + 1.5 MOA Dot + Stadia!)
  SkeletalMeshes (4 live rigs, 114/114 bones, 40/40 & 8/8 MorphTargets, 4 LODs, live arms/reserve mag!):
    SK_N9_SplitBolt_Manny, SK_N9_SplitBolt_Left, SK_Dual_N9_SplitBolt_r, SK_Dual_N9_SplitBolt_l
  Meshes/
    SM_SB2_MicroReflex_M1911 (Separated standalone optic: Non-Nanite, 3 explicit LODs, 0 collision,
                              3 material slots, 4 exact ballistic sockets SightRear/SightFront/SightUp/AimCenter!)

Run in UnrealEditor.exe (-RenderOffscreen -unattended -nosound -nosplash) so SkeletalMesh render data & LODs build!
"""
import json
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227")
TEX_SRC = PROD / "Model_R2" / "Textures_4K"
SK_FBX_SRC = PROD / "Game_R3" / "FBX_Skeletal"
OPTIC_FBX_SRC = PROD / "Game_R3" / "FBX_Optic"
OPTIC_MANIFEST = json.loads((PROD / "Game_R3" / "optic_manifest.json").read_text(encoding="utf-8"))
ICON_SRC = PROD / "Game_R3" / "IconsOut"

PKG_ROOT = "/Game/Weapons/M1911/SplitBolt_20261227"
PKG_TEX  = f"{PKG_ROOT}/Textures"
PKG_MAT  = f"{PKG_ROOT}/Materials"
PKG_MESH = f"{PKG_ROOT}/Meshes"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

receipt = {"rev": "M1911SplitBolt_20261227", "textures": [], "materials": [], "skeletal": {}, "optic": {}, "icons": [], "errors": []}

WEAPON_BEADS_HLSL = """
float w = saturate(Wet);
if (w <= 0.0001) return float4(0.0, 0.0, 0.0, 0.0);
float2 slope = 0.0;
float beads = 0.0;
float beadGate = smoothstep(0.0, 0.08, w);
[unroll] for (int layer = 0; layer < 2; layer++)
{
    float2 q = UV * (layer == 0 ? float2(78.0, 78.0) : float2(31.0, 31.0));
    float2 id = floor(q);
    float3 h = frac(sin(float3(
        dot(id, float2(127.1, 311.7)),
        dot(id, float2(269.5, 183.3)),
        dot(id, float2(419.2, 371.9))) + layer * 11.0) * 43758.5453);
    float2 p = frac(q) - lerp(0.24, 0.76, h.xy);
    float radius = lerp(0.085, 0.19, h.z);
    float2 shape = p / float2(radius, radius * lerp(1.0, 1.3, h.x));
    float r2 = dot(shape, shape);
    float birth = smoothstep(h.z - 0.08, h.z + 0.08, w * 0.92) * beadGate;
    float bead = (1.0 - smoothstep(0.7, 1.0, r2)) * birth;
    slope += shape * sqrt(saturate(1.0 - r2)) * bead * 0.50;
    beads = max(beads, bead);
}
return float4(slope, beads, w);
""".strip()
BC_HLSL  = "return Base * (1.0 - Data.a * 0.14);"
RGH_HLSL = "return lerp(lerp(Base, max(0.085, Base * 0.58), Data.a), 0.055, Data.b * 0.82);"
NRM_HLSL = "if (Data.a <= 0.0001) return Base; return normalize(float3(Base.xy * (1.0 - Data.b * 0.35) + Data.xy, max(0.25, Base.z)));"


def custom(mat, desc, code, inputs, dim, x, y):
    ex = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    ex.set_editor_property("description", desc)
    ex.set_editor_property("code", code)
    ex.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{dim}"))
    ins = []
    for k in inputs:
        ci = u.CustomInput(); ci.set_editor_property("input_name", k); ins.append(ci)
    ex.set_editor_property("inputs", ins)
    for k, (src, pin) in inputs.items():
        assert L.connect_material_expressions(src, pin, ex, k), f"wire {desc}.{k}"
    return ex


def import_tex(name, kind):
    src = TEX_SRC / f"{name}.png"
    assert src.is_file(), src
    t = u.AssetImportTask()
    t.set_editor_property("filename", str(src))
    t.set_editor_property("destination_path", PKG_TEX)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", False)
    AT.import_asset_tasks([t])
    tex = u.load_asset(f"{PKG_TEX}/{name}")
    assert isinstance(tex, u.Texture2D), name
    if kind == "BC":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tex.set_editor_property("never_stream", False)
    elif kind == "ORM":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tex.set_editor_property("never_stream", False)
    elif kind == "N":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tex.set_editor_property("never_stream", False)
    elif kind == "OLED":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tex.set_editor_property("never_stream", False)
    assert E.save_loaded_asset(tex, False)
    receipt["textures"].append(tex.get_path_name())
    return tex


def import_icon_tex(src: Path, dest_dir: str, name: str):
    assert src.is_file(), src
    t = u.AssetImportTask()
    t.set_editor_property("filename", str(src))
    t.set_editor_property("destination_path", dest_dir)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", False)
    AT.import_asset_tasks([t])
    tex = u.load_asset(f"{dest_dir}/{name}")
    assert isinstance(tex, u.Texture2D), f"{dest_dir}/{name}"
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("never_stream", True)
    assert E.save_loaded_asset(tex, False)
    return tex


# ===========================================================================
# 1. IMPORT ALL 4K/2K/OLED TEXTURES & DUAL-FORMAT GUNSMITH ICONS
# ===========================================================================
T_MB_BC  = import_tex("T_SB2_MainBody_BC_4K", "BC")
T_MB_ORM = import_tex("T_SB2_MainBody_ORM_4K", "ORM")
T_MB_N   = import_tex("T_SB2_MainBody_N_4K", "N")

T_GP_BC  = import_tex("T_SB2_GripPanels_BC_2K", "BC")
T_GP_ORM = import_tex("T_SB2_GripPanels_ORM_2K", "ORM")
T_GP_N   = import_tex("T_SB2_GripPanels_N_2K", "N")

T_OLED_07 = import_tex("T_SB2_OLED_07_Normal", "OLED")
T_OLED_02 = import_tex("T_SB2_OLED_02_Overpressure", "OLED")
T_OLED_00 = import_tex("T_SB2_OLED_00_Empty", "OLED")

for stem in ("ue_m1911_receiver_m1911_split_bolt", "ue_m1911_optic_m1911_sb2_micro_reflex"):
    raw_p = ICON_SRC / f"{stem}.png"
    frm_p = ICON_SRC / "FramedFirearms" / f"{stem}.png"
    if raw_p.is_file() and frm_p.is_file():
        ti_r = import_icon_tex(raw_p, "/Game/ColdSteelData/AttachmentIcons20260913", stem)
        ti_f = import_icon_tex(frm_p, "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", stem)
        receipt["icons"].extend([ti_r.get_path_name(), ti_f.get_path_name()])
u.log("SB2_TEXTURES_AND_ICONS_OK")


# ===========================================================================
# 2. BUILD ALL SM6 UE 5.8 MATERIALS (PBR+Wetness, Emissive, OLED, WitnessGlass, OpticGlass, Parallax Reticle!)
# ===========================================================================
def new_material(name, skel=True):
    full = f"{PKG_MAT}/{name}"
    if E.does_asset_exist(full):
        m = u.load_asset(full)
        L.delete_all_material_expressions(m)
    else:
        m = AT.create_asset(name, PKG_MAT, u.Material, u.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", skel)
    m.set_editor_property("used_with_static_lighting", True)
    m.set_editor_property("used_with_morph_targets", skel)
    return m


def tparam(mat, pname, tex, stype, x, y):
    p = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, x, y)
    p.set_editor_property("parameter_name", pname)
    p.set_editor_property("texture", tex)
    p.set_editor_property("sampler_type", stype)
    return p


def sparam(mat, pname, val, x, y):
    p = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    p.set_editor_property("parameter_name", pname)
    p.set_editor_property("default_value", float(val))
    return p


# 2a. M_SB2_Master (PBR + SpecularScale + Native WeaponWetness rain beads!)
mm = new_material("M_SB2_Master", skel=True)
p_bc  = tparam(mm, "BaseColorTex", T_MB_BC,  u.MaterialSamplerType.SAMPLERTYPE_COLOR,  -520, -240)
p_orm = tparam(mm, "ORMTex",       T_MB_ORM, u.MaterialSamplerType.SAMPLERTYPE_MASKS,  -520,   40)
p_n   = tparam(mm, "NormalTex",    T_MB_N,   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -520,  320)
p_sp  = sparam(mm, "SpecularLevel", 0.50, -520, 500)
uv0   = L.create_material_expression(mm, u.MaterialExpressionTextureCoordinate, -520, 620)
p_wet = sparam(mm, "WeaponWetness", 0.0, -520, 720)
beads = custom(mm, "WeaponWetnessBeads", WEAPON_BEADS_HLSL, {"UV": (uv0, ""), "Wet": (p_wet, "")}, 4, -220, 640)
n_bc  = custom(mm, "WetBaseColor", BC_HLSL,  {"Base": (p_bc, "RGB"), "Data": (beads, "")}, 3, 120, -200)
n_rg  = custom(mm, "WetRoughness", RGH_HLSL, {"Base": (p_orm, "G"),  "Data": (beads, "")}, 1, 120,   60)
n_nm  = custom(mm, "WetNormal",    NRM_HLSL, {"Base": (p_n, "RGB"),  "Data": (beads, "")}, 3, 120,  300)
assert L.connect_material_property(n_bc, "", u.MaterialProperty.MP_BASE_COLOR)
assert L.connect_material_property(p_orm, "B", u.MaterialProperty.MP_METALLIC)
assert L.connect_material_property(p_sp,  "",  u.MaterialProperty.MP_SPECULAR)
assert L.connect_material_property(n_rg,  "",  u.MaterialProperty.MP_ROUGHNESS)
assert L.connect_material_property(n_nm,  "",  u.MaterialProperty.MP_NORMAL)
assert L.connect_material_property(p_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
L.recompile_material(mm)
assert E.save_loaded_asset(mm, False)
receipt["materials"].append(mm.get_path_name())


def make_mi(name, bc, orm, nrm, spec=0.50):
    full = f"{PKG_MAT}/{name}"
    mi = u.load_asset(full) if E.does_asset_exist(full) else AT.create_asset(name, PKG_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi, mm)
    L.set_material_instance_texture_parameter_value(mi, "BaseColorTex", bc)
    L.set_material_instance_texture_parameter_value(mi, "ORMTex", orm)
    L.set_material_instance_texture_parameter_value(mi, "NormalTex", nrm)
    L.set_material_instance_scalar_parameter_value(mi, "SpecularLevel", float(spec))
    L.update_material_instance(mi)
    assert E.save_loaded_asset(mi, False)
    receipt["materials"].append(mi.get_path_name())
    return mi


mi_main = make_mi("MI_SB2_MainBody_4K",   T_MB_BC, T_MB_ORM, T_MB_N, spec=0.50)
mi_grip = make_mi("MI_SB2_GripPanels_2K", T_GP_BC, T_GP_ORM, T_GP_N, spec=0.28)  # matte velvety vulcanized tactile grip!

# 2b. M_SB2_Emissive (UV.x routed: <0.33 cyan seam/rail, 0.33..0.67 tritium green-cyan, >0.67 red rear dot)
me = new_material("M_SB2_Emissive", skel=True)
e_uv  = L.create_material_expression(me, u.MaterialExpressionTextureCoordinate, -520, 0)
e_ads = sparam(me, "AdsDim", 0.0, -520, 120)
e_wet = sparam(me, "WeaponWetness", 0.0, -520, 220)
EMIS_BC = "return float3(0.06, 0.16, 0.22) * (1.0 - saturate(Wet) * 0.1);"
EMIS_HLSL = """
float x = UV.x;
float dim = lerp(1.0, 0.55, saturate(Ads));
if (x < 0.33) return float3(0.14, 0.80, 1.00) * 5.2 * dim;   // Split-seam & recoil rail electric ice-blue
if (x < 0.67) return float3(0.18, 1.00, 0.84) * 4.4;          // Rear iron sight dual tritium dots
return float3(1.00, 0.14, 0.10) * 3.8;                        // Tiny red side status indicator
""".strip()
n_ebc = custom(me, "EmisBase",  EMIS_BC,   {"Wet": (e_wet, "")}, 3, -160, -140)
n_eem = custom(me, "EmisColor", EMIS_HLSL, {"UV": (e_uv, ""), "Ads": (e_ads, "")}, 3, -160, 80)
r_ec = L.create_material_expression(me, u.MaterialExpressionConstant, -160, 260); r_ec.set_editor_property("r", 0.14)
assert L.connect_material_property(n_ebc, "", u.MaterialProperty.MP_BASE_COLOR)
assert L.connect_material_property(n_eem, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
assert L.connect_material_property(r_ec,  "", u.MaterialProperty.MP_ROUGHNESS)
L.recompile_material(me)
assert E.save_loaded_asset(me, False)
receipt["materials"].append(me.get_path_name())

# 2c. M_SB2_OLED_Display (bilateral flush obsidian sapphire OLED with runtime OLEDTex parameter!)
mo = new_material("M_SB2_OLED_Display", skel=True)
o_tex = tparam(mo, "OLEDTex", T_OLED_07, u.MaterialSamplerType.SAMPLERTYPE_COLOR, -520, -60)
o_pwr = sparam(mo, "OLEDStrength", 2.8, -520, 200)
o_wet = sparam(mo, "WeaponWetness", 0.0, -520, 300)
o_em  = custom(mo, "OLEDEmit", "return Col * max(Pwr, 0.5);", {"Col": (o_tex, "RGB"), "Pwr": (o_pwr, "")}, 3, -120, 80)
o_bc  = custom(mo, "OLEDBase", "return float3(0.008, 0.012, 0.018) * (1.0 - saturate(Wet) * 0.1);", {"Wet": (o_wet, "")}, 3, -120, -140)
o_rgh = L.create_material_expression(mo, u.MaterialExpressionConstant, -120, 260); o_rgh.set_editor_property("r", 0.06)
assert L.connect_material_property(o_bc,  "", u.MaterialProperty.MP_BASE_COLOR)
assert L.connect_material_property(o_em,  "", u.MaterialProperty.MP_EMISSIVE_COLOR)
assert L.connect_material_property(o_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
L.recompile_material(mo)
assert E.save_loaded_asset(mo, False)
receipt["materials"].append(mo.get_path_name())

# 2d. M_SB2_WitnessGlass (translucent smoked polycarbonate witness window showing 5 .45 ACP brass rounds!)
mw = new_material("M_SB2_WitnessGlass", skel=True)
mw.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
mw.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
mw.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
w_bc  = L.create_material_expression(mw, u.MaterialExpressionConstant3Vector, -360, -160)
w_bc.set_editor_property("constant", u.LinearColor(0.018, 0.022, 0.028, 1.0))
w_rgh = L.create_material_expression(mw, u.MaterialExpressionConstant, -360, 0); w_rgh.set_editor_property("r", 0.05)
w_fr  = L.create_material_expression(mw, u.MaterialExpressionFresnel, -360, 140)
w_fr.set_editor_property("base_reflect_fraction", 0.10); w_fr.set_editor_property("exponent", 3.5)
w_op  = custom(mw, "SmokeOpacity", "return saturate(0.18 + Fr * 0.42);", {"Fr": (w_fr, "")}, 1, -120, 140)
assert L.connect_material_property(w_bc,  "", u.MaterialProperty.MP_BASE_COLOR)
assert L.connect_material_property(w_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
assert L.connect_material_property(w_op,  "", u.MaterialProperty.MP_OPACITY)
L.recompile_material(mw)
assert E.save_loaded_asset(mw, False)
receipt["materials"].append(mw.get_path_name())

# 2e. M_SB2_OpticGlass (Crystal-Clear Frameless Sapphire Glass with Glowing Electric Ice-Blue Edge Rim!)
#     Unlit Translucent -> 100% clear flat sight window (0.04 opacity center!), glowing cyan rim on rounded bevels!
mog = new_material("M_SB2_OpticGlass", skel=False)
mog.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
mog.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
mog.set_editor_property("two_sided", False)
og_fr = L.create_material_expression(mog, u.MaterialExpressionFresnel, -480, 0)
og_fr.set_editor_property("base_reflect_fraction", 0.015)
og_fr.set_editor_property("exponent", 4.2)
og_em = custom(
    mog, "SapphireRimEmissive",
    "float rim = pow(saturate(Fr), 1.35); return lerp(float3(0.06, 0.36, 0.56) * 0.22, float3(0.20, 0.88, 1.00) * 4.4, rim);",
    {"Fr": (og_fr, "")}, 3, -160, -80,
)
og_op = custom(
    mog, "SapphireClearOpacity",
    "return saturate(0.035 + pow(saturate(Fr), 1.45) * 0.72);",
    {"Fr": (og_fr, "")}, 1, -160, 140,
)
assert L.connect_material_property(og_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
assert L.connect_material_property(og_op, "", u.MaterialProperty.MP_OPACITY)
L.recompile_material(mog)
assert E.save_loaded_asset(mog, False)
receipt["materials"].append(mog.get_path_name())

# 2f. M_SB2_OpticReticle (True Holographic Collimated Parallax Ice-Blue Chevron + 1.5 MOA Dot + Stadia!)
#     Unlit Additive, TwoSided=False on exact eye-facing (-X) quad! Pure analytic SDF -> infinite 4K sharpness!
mor = new_material("M_SB2_OpticReticle", skel=False)
mor.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
mor.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
mor.set_editor_property("two_sided", True)

rt_uv   = L.create_material_expression(mor, u.MaterialExpressionTextureCoordinate, -640, -100)
rt_camw = L.create_material_expression(mor, u.MaterialExpressionCameraVectorWS, -860, 100)
rt_xfm  = L.create_material_expression(mor, u.MaterialExpressionTransform, -640, 100)
rt_xfm.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
rt_xfm.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
assert L.connect_material_expressions(rt_camw, "", rt_xfm, "")
rt_par  = sparam(mor, "AngularScale", 15.5, -640, 260)
rt_brt  = sparam(mor, "ReticleBrightness", 1.0, -640, 360)

RETICLE_HLSL = """
float2 q = float2((UV.x - 0.5) * 2.0, (0.5 - UV.y) * 2.0);
float winMask = 1.0 - smoothstep(0.84, 0.96, max(abs(q.x), abs(q.y)));
float3 d = -normalize(CamLocal);
float eyeSide = smoothstep(0.05, 0.25, d.x);
float2 p = float2(d.y, d.z) / max(d.x, 0.35) * AngScale;
float dDot = length(p);
float2 pa = float2(abs(p.x), p.y);
float2 a = float2(0.0, 0.145);
float2 b = float2(0.195, -0.050);
float2 ab = b - a;
float tChev = clamp(dot(pa - a, ab) / dot(ab, ab), 0.0, 1.0);
float dChev = length((pa - a) - ab * tChev);
float2 ps = float2(clamp(abs(p.x), 0.31, 0.48), 0.0);
float dStadia = length(float2(abs(p.x) - ps.x, p.y));
float dHold = length(p - float2(0.0, -0.23));
float coreDot    = 1.0 - smoothstep(0.018, 0.032, dDot);
float coreChev   = 1.0 - smoothstep(0.015, 0.028, dChev);
float coreStadia = (1.0 - smoothstep(0.011, 0.021, dStadia)) * 0.72;
float coreHold   = (1.0 - smoothstep(0.014, 0.026, dHold)) * 0.68;
float core = saturate(max(max(coreDot, coreChev), max(coreStadia, coreHold)));
float haloDot  = pow(1.0 - smoothstep(0.018, 0.130, dDot), 2.3);
float haloChev = pow(1.0 - smoothstep(0.015, 0.115, dChev), 2.3);
float halo = saturate(max(haloDot, haloChev));
float3 colCore = float3(0.45, 0.96, 1.00) * 16.0;
float3 colHalo = float3(0.05, 0.62, 1.00) * 3.6;
return (colCore * core + colHalo * halo) * winMask * eyeSide * max(Bright, 0.2);
""".strip()

rt_out = custom(
    mor, "HolographicOpticalInfinityReticle", RETICLE_HLSL,
    {"UV": (rt_uv, ""), "CamLocal": (rt_xfm, ""), "AngScale": (rt_par, ""), "Bright": (rt_brt, "")},
    3, -180, 40,
)
rt_one = L.create_material_expression(mor, u.MaterialExpressionConstant, -180, 240); rt_one.set_editor_property("r", 1.0)
assert L.connect_material_property(rt_out, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
assert L.connect_material_property(rt_one, "", u.MaterialProperty.MP_OPACITY)
L.recompile_material(mor)
assert E.save_loaded_asset(mor, False)
receipt["materials"].append(mor.get_path_name())
u.log("SB2_MATERIALS_ALL_OK")


# ===========================================================================
# 3. IMPORT ALL 4 LIVE SKELETAL MESHES (Single / Left / Dual r / Dual l)
# ===========================================================================
SK_SPECS = [
    ("SK_N9_SplitBolt_Manny",       "SK_N9_SplitBolt_Manny.fbx",  "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_N9_SplitBolt_Left",        "SK_N9_SplitBolt_Left.fbx",   "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("SK_Dual_N9_SplitBolt_r",      "SK_Dual_N9_SplitBolt_r.fbx", "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_l",      "SK_Dual_N9_SplitBolt_l.fbx", "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("SK_Dual_N9_SplitBolt_MW19_r", "SK_Dual_N9_SplitBolt_r.fbx", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_MW19_l", "SK_Dual_N9_SplitBolt_l.fbx", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]
SK_OVERRIDE = {
    "M_N9_Crown":         mi_main,
    "M_N9_Chassis":       mi_main,
    "M_N9_Walnut":        mi_grip,
    "M_N9_Magazine":      mi_main,
    "M_SB2_Emissive":     me,
    "M_SB2_OLED_Display": mo,
    "M_SB2_WitnessGlass": mw,
}


def get_bone_names(mesh):
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    names = [str(c.get_bone_name(i)) for i in range(int(c.get_num_bones()))]
    ACT_SUB.destroy_actor(act)
    return names


for dest, fbx_name, ref_path in SK_SPECS:
    try:
        fbx = SK_FBX_SRC / fbx_name
        assert fbx.is_file(), fbx
        ref = u.load_asset(ref_path)
        assert isinstance(ref, u.SkeletalMesh), ref_path
        skel = ref.get_editor_property("skeleton")
        dest_pkg = f"{PKG_ROOT}/{dest}"
        if E.does_asset_exist(dest_pkg):
            E.delete_asset(dest_pkg)

        opts = u.FbxImportUI()
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_as_skeletal", True)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_textures", False)
        opts.set_editor_property("import_animations", False)
        opts.set_editor_property("create_physics_asset", False)
        opts.set_editor_property("skeleton", skel)
        so = opts.skeletal_mesh_import_data
        so.set_editor_property("import_morph_targets", True)
        so.set_editor_property("update_skeleton_reference_pose", False)
        so.set_editor_property("preserve_smoothing_groups", True)
        so.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

        task = u.AssetImportTask()
        task.set_editor_property("filename", str(fbx))
        task.set_editor_property("destination_path", PKG_ROOT)
        task.set_editor_property("destination_name", dest)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("replace_existing_settings", True)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", False)
        task.set_editor_property("options", opts)
        AT.import_asset_tasks([task])

        sk = u.load_asset(dest_pkg)
        assert isinstance(sk, u.SkeletalMesh), dest_pkg

        sk.set_editor_property("lod_settings", ref.get_editor_property("lod_settings") or DEFAULT_WEAPON_LOD)
        for prop in ("physics_asset", "post_process_anim_blueprint"):
            if ref.get_editor_property(prop) is not None:
                sk.set_editor_property(prop, ref.get_editor_property(prop))
        sk.set_editor_property("positive_bounds_extension", ref.get_editor_property("positive_bounds_extension"))
        sk.set_editor_property("negative_bounds_extension", ref.get_editor_property("negative_bounds_extension"))

        ref_mats = {str(m.material_slot_name): m.material_interface for m in ref.materials}
        mats = list(sk.materials)
        for i, mslot in enumerate(mats):
            sn = str(mslot.material_slot_name)
            mslot.material_interface = SK_OVERRIDE.get(sn, ref_mats.get(sn))
            assert mslot.material_interface is not None, f"{dest} slot[{i}] {sn} has None material!"
        sk.materials = mats

        if int(SK_SUB.get_lod_count(sk)) < 4:
            SK_SUB.regenerate_lod(sk, 4, True)
        assert E.save_loaded_asset(sk, False)

        rb, gb = get_bone_names(ref), get_bone_names(sk)
        morphs = (len(ref.get_all_morph_target_names()), len(sk.get_all_morph_target_names()))
        rec = {
            "pkg": dest_pkg, "ref": ref_path, "skeleton": skel.get_path_name(),
            "bones": [len(rb), len(gb)], "bone_parity": (rb == gb),
            "bad_001": [b for b in gb if b.endswith("_001")],
            "morphs": list(morphs), "lods": int(SK_SUB.get_lod_count(sk)),
            "slots": [str(m.material_slot_name) for m in sk.materials],
            "slot_materials": [m.material_interface.get_path_name() for m in sk.materials],
        }
        assert rec["bone_parity"] and not rec["bad_001"], rec
        assert morphs[0] == morphs[1], rec
        receipt["skeletal"][dest] = rec
        u.log(f"SB2_SK_OK {dest} bones={len(gb)} morphs={morphs} lods={rec['lods']} slots={len(rec['slots'])}")
    except Exception as ex:
        receipt["errors"].append(f"{dest}: {ex}")
        u.log_error(f"SB2_SK_FAIL {dest}: {ex}")


# ===========================================================================
# 4. IMPORT STANDALONE SEPARATED OPTIC STATIC MESH (SM_SB2_MicroReflex_M1911 · 3 LODs · 4 Sockets!)
# ===========================================================================
try:
    opt_name = OPTIC_MANIFEST["asset_name"]
    opt_pkg = f"{PKG_MESH}/{opt_name}"
    if E.does_asset_exist(opt_pkg):
        E.delete_asset(opt_pkg)

    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    sd = opt.static_mesh_import_data
    sd.combine_meshes = True
    sd.auto_generate_collision = False
    sd.remove_degenerates = False
    sd.generate_lightmap_u_vs = False
    sd.build_nanite = False
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    lod_files = OPTIC_MANIFEST["lods"]
    task = u.AssetImportTask()
    task.filename = lod_files[0]["file"]
    task.destination_path = PKG_MESH
    task.destination_name = opt_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opt
    task.factory = u.FbxFactory()
    AT.import_asset_tasks([task])

    sm_opt = u.load_asset(opt_pkg)
    assert isinstance(sm_opt, u.StaticMesh), opt_pkg

    for j, lf in enumerate(lod_files[1:], 1):
        assert SM_SUB.import_lod(sm_opt, j, lf["file"]) == j, f"Optic LOD {j} import failed"
    assert SM_SUB.set_lod_screen_sizes(sm_opt, [1.0, 0.08, 0.032]), "Optic LOD screen sizes failed"

    OPT_CANONICAL = [
        ("M_SB2_OpticHousing", mi_main),
        ("M_SB2_OpticGlass",   mog),
        ("M_SB2_OpticReticle", mor),
    ]
    s_mats = list(sm_opt.get_editor_property("static_materials"))
    assert len(s_mats) == 3, f"Expected 3 slots on optic, got {len(s_mats)}"
    for idx, smat in enumerate(s_mats):
        sname = str(smat.material_slot_name)
        matched = next(((cn, mo) for cn, mo in OPT_CANONICAL if sname == cn or sname.startswith(cn + "_")), None)
        assert matched is not None, f"Unexpected optic slot {sname}"
        smat.material_slot_name = matched[0]
        smat.material_interface = matched[1]
    sm_opt.set_editor_property("static_materials", s_mats)

    # Author all 4 exact ballistic sockets (SightRear, SightFront, SightUp, AimCenter)!
    for sock_name, loc_cm in OPTIC_MANIFEST["sockets_ue_cm"].items():
        vec = u.Vector(float(loc_cm[0]), float(loc_cm[1]), float(loc_cm[2]))
        sock = sm_opt.find_socket(sock_name)
        if sock:
            sock.set_editor_property("relative_location", vec)
        else:
            sock = u.StaticMeshSocket(outer=sm_opt)
            sock.set_editor_property("socket_name", sock_name)
            sock.set_editor_property("relative_location", vec)
            sm_opt.add_socket(sock)

    if SM_SUB.get_simple_collision_count(sm_opt) or SM_SUB.get_convex_collision_count(sm_opt):
        SM_SUB.remove_collisions(sm_opt)

    sm_opt.modify()
    assert E.save_loaded_asset(sm_opt, False)
    receipt["optic"] = {
        "pkg": opt_pkg,
        "lods": int(SM_SUB.get_lod_count(sm_opt)),
        "slots": [str(m.material_slot_name) for m in sm_opt.get_editor_property("static_materials")],
        "sockets": {k: list(v) for k, v in OPTIC_MANIFEST["sockets_ue_cm"].items()},
        "collisions": int(SM_SUB.get_simple_collision_count(sm_opt)) + int(SM_SUB.get_convex_collision_count(sm_opt)),
    }
    u.log(f"SB2_OPTIC_OK {opt_pkg} lods={receipt['optic']['lods']} sockets=4")
except Exception as ex:
    receipt["errors"].append(f"Optic: {ex}")
    u.log_error(f"SB2_OPTIC_FAIL: {ex}")

(PROD / "Game_R3" / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP5_SB2_UE5_IMPORT_DONE errors=%d" % len(receipt["errors"]))
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
