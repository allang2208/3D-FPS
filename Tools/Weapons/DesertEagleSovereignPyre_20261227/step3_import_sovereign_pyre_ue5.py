"""Step 3: Formal UE 5.8 -NullRHI Import of Desert Eagle .50 AE Legendary Body "SOVEREIGN PYRE V3"
under /Game/Weapons/DesertEagle/SovereignPyre_20261227/:
  - 6 PBR Textures: T_DE50_Pyre_Body_{BC,ORM,N} (4K streaming) + T_DE50_Pyre_Mag_{BC,ORM,N} (2K streaming)
  - 2 Master Materials + 2 Material Instances:
      * M_DE50_SovereignPyre_Master (native WeaponWetness + PyreArmed subtle gold sheen + StaticLighting + SkeletalMesh)
      * MI_DE50_SovereignPyre_Body, MI_DE50_SovereignPyre_Mag
      * M_DE50_SovereignPyre_Core (UV-split dynamic MID: U<0.5 = 3-Port Brass/Amber Turbine Core driven by
        PyrePressure 0..1 & PyreArmed 0..1 & AdsDim; U>=0.5 = crisp constant green Tritium 3-dot sights; + WeaponWetness!)
  - 3 V10 Skeletal Meshes (preserving 90/90 Single & 8/8 Dual MorphTargets, 100% V10 BareSkinV10 arms,
    4 explicit LODs via DA_FactoryWeapon_LOD, exact PhysicsAsset / PostProcessAnimBP / Bounds):
      * SK_DE50_SovereignPyre_Manny  (Single-Wield 1P/3P, exact SK_DE50_Manny_Skeleton)
      * SK_Dual_DE50_SovereignPyre_r (Dual-Wield Right,   exact SK_Dual_DE50_r_Skeleton)
      * SK_Dual_DE50_SovereignPyre_l (Dual-Wield Left,    exact SK_Dual_DE50_l_Skeleton)
  - 2 Dual-Format ColdSteel Gunsmith Icon Texture2Ds:
      * /Game/ColdSteelData/AttachmentIcons20260913/ue_desert_eagle_receiver_de50_sovereign_pyre
      * /Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_desert_eagle_receiver_de50_sovereign_pyre
"""
import json
from pathlib import Path
import unreal as u

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Must run inside UnrealEditor-Cmd -run=pythonscript")

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleSovereignPyre_20261227")
TEX_SRC  = PROD_DIR / "Textures_4K"
FBX_SRC  = PROD_DIR / "Model_R1" / "FBX"
ICON_SRC = PROD_DIR / "Model_R1" / "IconsOut"

PKG_ROOT = "/Game/Weapons/DesertEagle/SovereignPyre_20261227"
PKG_TEX  = f"{PKG_ROOT}/Textures"
PKG_MAT  = f"{PKG_ROOT}/Materials"

E       = u.EditorAssetLibrary
AT      = u.AssetToolsHelpers.get_asset_tools()
L       = u.MaterialEditingLibrary
SK_SUB  = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)

DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
MI_BARESKIN_V10    = u.load_asset("/Game/Characters/ModularOutfit20260924/BareSkinV10/MI_BareSkinV10")
assert MI_BARESKIN_V10 is not None, "Missing MI_BareSkinV10!"

# Official FPSGAME WeaponBeads.hlsl with strict dry early-out (Wet <= 0.0001 -> exact zero, zero dry drift)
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


def make_custom_input(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def create_custom(mat, desc: str, code: str, inputs: dict, out_dim: int, x: int, y: int):
    ex = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    ex.set_editor_property("description", desc)
    ex.set_editor_property("code", code)
    ex.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{out_dim}"))
    ex.set_editor_property("inputs", [make_custom_input(k) for k in inputs.keys()])
    for name, (src, pin) in inputs.items():
        assert L.connect_material_expressions(src, pin, ex, name), f"Wire failed {desc}.{name}"
    return ex


# ===========================================================================
# 1. IMPORT 6 PBR TEXTURES (4K BODY + 2K MAG, STREAMING, STRICT COMPRESSION)
# ===========================================================================
def import_tex(src_path: Path, dest_dir: str, dest_name: str, kind: str):
    assert src_path.is_file(), f"Missing texture {src_path}"
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(src_path))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    tex = u.load_asset(f"{dest_dir}/{dest_name}")
    assert isinstance(tex, u.Texture2D), f"Failed texture load {dest_dir}/{dest_name}"
    if kind == "BC":
        # Use TC_BC7 (high-precision 8-bit BC7) instead of blocky 4-bit DXT1 so fine Gold Damascus & 1P rear slide stay razor-crisp!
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
    elif kind == "UI":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("never_stream", True)
    assert E.save_loaded_asset(tex, False)
    return tex


t_body_bc  = import_tex(TEX_SRC / "T_DE50_Pyre_Body_BC.png",  PKG_TEX, "T_DE50_Pyre_Body_BC",  "BC")
t_body_orm = import_tex(TEX_SRC / "T_DE50_Pyre_Body_ORM.png", PKG_TEX, "T_DE50_Pyre_Body_ORM", "ORM")
t_body_n   = import_tex(TEX_SRC / "T_DE50_Pyre_Body_N.png",   PKG_TEX, "T_DE50_Pyre_Body_N",   "N")

t_mag_bc   = import_tex(TEX_SRC / "T_DE50_Pyre_Mag_BC.png",   PKG_TEX, "T_DE50_Pyre_Mag_BC",   "BC")
t_mag_orm  = import_tex(TEX_SRC / "T_DE50_Pyre_Mag_ORM.png",  PKG_TEX, "T_DE50_Pyre_Mag_ORM",  "ORM")
t_mag_n    = import_tex(TEX_SRC / "T_DE50_Pyre_Mag_N.png",    PKG_TEX, "T_DE50_Pyre_Mag_N",    "N")

# Import dual-format ColdSteel Gunsmith icons
ICON_STEM = "ue_desert_eagle_receiver_de50_sovereign_pyre"
t_icon_raw    = import_tex(ICON_SRC / f"{ICON_STEM}.png",                   "/Game/ColdSteelData/AttachmentIcons20260913",                ICON_STEM, "UI")
t_icon_framed = import_tex(ICON_SRC / "FramedFirearms" / f"{ICON_STEM}.png", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", ICON_STEM, "UI")
u.log("TEXTURES_AND_ICONS_IMPORTED_OK")


# ===========================================================================
# 2. CREATE MASTER PBR MATERIAL (WITH NATIVE WeaponWetness) + BODY/MAG INSTANCES
# ===========================================================================
def create_or_reset_material(pkg_dir: str, name: str):
    full = f"{pkg_dir}/{name}"
    if E.does_asset_exist(full):
        mat = u.load_asset(full)
        L.delete_all_material_expressions(mat)
    else:
        mat = AT.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_static_lighting", True)
    return mat


m_master = create_or_reset_material(PKG_MAT, "M_DE50_SovereignPyre_Master")

p_bc = L.create_material_expression(m_master, u.MaterialExpressionTextureSampleParameter2D, -520, -240)
p_bc.set_editor_property("parameter_name", "BaseColorTex")
p_bc.set_editor_property("texture", t_body_bc)
p_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

p_orm = L.create_material_expression(m_master, u.MaterialExpressionTextureSampleParameter2D, -520, 40)
p_orm.set_editor_property("parameter_name", "ORMTex")
p_orm.set_editor_property("texture", t_body_orm)
p_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

p_n = L.create_material_expression(m_master, u.MaterialExpressionTextureSampleParameter2D, -520, 320)
p_n.set_editor_property("parameter_name", "NormalTex")
p_n.set_editor_property("texture", t_body_n)
p_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

uv0 = L.create_material_expression(m_master, u.MaterialExpressionTextureCoordinate, -520, 620)
uv0.set_editor_property("coordinate_index", 0)
p_wet = L.create_material_expression(m_master, u.MaterialExpressionScalarParameter, -520, 720)
p_wet.set_editor_property("parameter_name", "WeaponWetness")
p_wet.set_editor_property("default_value", 0.0)

beads = create_custom(m_master, "WeaponWetnessBeads", WEAPON_BEADS_HLSL, {"UV": (uv0, ""), "Wet": (p_wet, "")}, 4, -220, 640)

n_bc  = create_custom(m_master, "WetBaseColor", BC_HLSL,  {"Base": (p_bc, "RGB"), "Data": (beads, "")}, 3, 120, -200)
n_rgh = create_custom(m_master, "WetRoughness", RGH_HLSL, {"Base": (p_orm, "G"),  "Data": (beads, "")}, 1, 120, 60)
n_nrm = create_custom(m_master, "WetNormal",    NRM_HLSL, {"Base": (p_n, "RGB"),  "Data": (beads, "")}, 3, 120, 300)

assert L.connect_material_property(n_bc,  "",  u.MaterialProperty.MP_BASE_COLOR)
assert L.connect_material_property(p_orm, "B", u.MaterialProperty.MP_METALLIC)
assert L.connect_material_property(n_rgh, "",  u.MaterialProperty.MP_ROUGHNESS)
assert L.connect_material_property(n_nrm, "",  u.MaterialProperty.MP_NORMAL)
assert L.connect_material_property(p_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

L.recompile_material(m_master)
assert E.save_loaded_asset(m_master, False)


def create_mi(name: str, bc_tex, orm_tex, n_tex):
    full = f"{PKG_MAT}/{name}"
    if E.does_asset_exist(full):
        mi = u.load_asset(full)
    else:
        mi = AT.create_asset(name, PKG_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi, m_master)
    L.set_material_instance_texture_parameter_value(mi, "BaseColorTex", bc_tex)
    L.set_material_instance_texture_parameter_value(mi, "ORMTex", orm_tex)
    L.set_material_instance_texture_parameter_value(mi, "NormalTex", n_tex)
    L.update_material_instance(mi)
    assert E.save_loaded_asset(mi, False)
    return mi


mi_body = create_mi("MI_DE50_SovereignPyre_Body", t_body_bc, t_body_orm, t_body_n)
mi_mag  = create_mi("MI_DE50_SovereignPyre_Mag",  t_mag_bc,  t_mag_orm,  t_mag_n)


# ===========================================================================
# 3. CREATE DYNAMIC CORE MATERIAL (M_DE50_SovereignPyre_Core):
#    UV.x < 0.5 -> 3-Port Machined Brass/Amber Turbine Core driven by PyrePressure (0..1) + PyreArmed (0..1)
#    UV.x >= 0.5 -> Crisp constant Emerald-Green 3-Dot Tritium Iron Sights!
#    Also natively includes WeaponWetness so zero rain-wetness solid gaps!
# ===========================================================================
m_core = create_or_reset_material(PKG_MAT, "M_DE50_SovereignPyre_Core")

c_uv = L.create_material_expression(m_core, u.MaterialExpressionTextureCoordinate, -560, 0)
c_uv.set_editor_property("coordinate_index", 0)
c_time = L.create_material_expression(m_core, u.MaterialExpressionTime, -560, 120)

def mk_scalar(mat, pname, default, x, y):
    sp = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    sp.set_editor_property("parameter_name", pname)
    sp.set_editor_property("default_value", float(default))
    return sp

p_press = mk_scalar(m_core, "PyrePressure",  0.0, -560, 220)
p_armed = mk_scalar(m_core, "PyreArmed",     0.0, -560, 320)
p_ads   = mk_scalar(m_core, "AdsDim",        0.0, -560, 420)
p_cwet  = mk_scalar(m_core, "WeaponWetness", 0.0, -560, 540)

CORE_BC_HLSL = """
float isTrit = step(0.5, UV.x);
float heat = saturate(Pressure * 0.6 + Armed);
// Cold idle: deep dark burnished antique bronze inside 4 turbine vents (high contrast against champagne gold shroud!)
float3 bronzeCold = float3(0.24, 0.13, 0.045);
float3 bronzeHot  = float3(0.75, 0.28, 0.04);
float3 coreBC     = lerp(bronzeCold, bronzeHot, heat);
float3 tritBC     = float3(0.08, 0.94, 0.24);
return lerp(coreBC, tritBC, isTrit) * (1.0 - saturate(Wet) * 0.14);
""".strip()

CORE_RGH_HLSL = """
float isTrit = step(0.5, UV.x);
float baseR = lerp(0.32, 0.16, isTrit);
return lerp(baseR, 0.07, saturate(Wet));
""".strip()

CORE_MET_HLSL = """
float isTrit = step(0.5, UV.x);
float heat = saturate(Pressure * 0.4 + Armed * 0.8);
return lerp(lerp(0.92, 0.35, heat), 0.05, isTrit);
""".strip()

CORE_EMIT_HLSL = """
float isTrit = step(0.5, UV.x);
float p = saturate(Pressure);
float a = saturate(Armed);
float dim = lerp(1.0, 0.55, saturate(AdsDim));
float pulse = 0.86 + 0.14 * sin(T * (3.5 + p * 4.5 + a * 7.0));
// Pure zero-blue deep ember -> magma orange -> blazing furnace orange-gold (stays rich saturated orange under ACES!)
float3 colEmber  = float3(1.00, 0.11, 0.002);
float3 colMagma  = float3(1.00, 0.24, 0.006);
float3 coreCol   = lerp(colEmber, colMagma, saturate(p * 0.55 + a * 0.70));
float coreStr    = (0.04 + p * 6.5 + a * 11.5) * pulse * dim;
float3 tritEmit  = float3(0.06, 1.00, 0.24) * 4.4;
return lerp(coreCol * coreStr, tritEmit, isTrit);
""".strip()

n_cbc  = create_custom(m_core, "CoreBaseColor", CORE_BC_HLSL,  {"UV": (c_uv, ""), "Pressure": (p_press, ""), "Armed": (p_armed, ""), "Wet": (p_cwet, "")}, 3, 60, -180)
n_cmet = create_custom(m_core, "CoreMetallic",  CORE_MET_HLSL, {"UV": (c_uv, ""), "Pressure": (p_press, ""), "Armed": (p_armed, "")}, 1, 60, -40)
n_crgh = create_custom(m_core, "CoreRoughness", CORE_RGH_HLSL, {"UV": (c_uv, ""), "Wet": (p_cwet, "")}, 1, 60, 80)
n_cemi = create_custom(m_core, "CoreEmissive",  CORE_EMIT_HLSL, {
    "UV": (c_uv, ""), "Pressure": (p_press, ""), "Armed": (p_armed, ""), "AdsDim": (p_ads, ""), "T": (c_time, "")
}, 3, 60, 240)

assert L.connect_material_property(n_cbc,  "", u.MaterialProperty.MP_BASE_COLOR)
assert L.connect_material_property(n_cmet, "", u.MaterialProperty.MP_METALLIC)
assert L.connect_material_property(n_crgh, "", u.MaterialProperty.MP_ROUGHNESS)
assert L.connect_material_property(n_cemi, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

L.recompile_material(m_core)
assert E.save_loaded_asset(m_core, False)
u.log("MATERIALS_BUILT_OK")


# ===========================================================================
# 4. IMPORT ALL 3 V10 SKELETAL MESHES (SINGLE + DUAL R + DUAL L) + 4-LOD + HARD GATE
# ===========================================================================
SK_SPECS = [
    (
        "SK_DE50_SovereignPyre_Manny",
        "/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny",
        "/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny_Skeleton",
        90,
        [
            ("M_DE50_Manny_UpperArm",  MI_BARESKIN_V10),
            ("M_DE50_Manny_Forearm",   MI_BARESKIN_V10),
            ("M_DE50_Manny_Hand",      MI_BARESKIN_V10),
            ("M_DE50_Pyre_Body",       mi_body),
            ("M_DE50_Pyre_Core",       m_core),
            ("M_DE50_Magazine",        mi_mag),
            ("M_DE50_ReserveMagazine", mi_mag),
        ],
    ),
    (
        "SK_Dual_DE50_SovereignPyre_r",
        "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r",
        "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r_Skeleton",
        8,
        [
            ("M_DE50_Manny_UpperArm", MI_BARESKIN_V10),
            ("M_DE50_Manny_Forearm",  MI_BARESKIN_V10),
            ("M_DE50_Manny_Hand",     MI_BARESKIN_V10),
            ("M_DE50_Pyre_Body",      mi_body),
            ("M_DE50_Pyre_Core",      m_core),
            ("M_DE50_Magazine",       mi_mag),
        ],
    ),
    (
        "SK_Dual_DE50_SovereignPyre_l",
        "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l",
        "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l_Skeleton",
        8,
        [
            ("M_DE50_Manny_UpperArm", MI_BARESKIN_V10),
            ("M_DE50_Manny_Forearm",  MI_BARESKIN_V10),
            ("M_DE50_Manny_Hand",     MI_BARESKIN_V10),
            ("M_DE50_Pyre_Body",      mi_body),
            ("M_DE50_Pyre_Core",      m_core),
            ("M_DE50_Magazine",       mi_mag),
        ],
    ),
]

receipt = {"rev": "DesertEagleSovereignPyre_20261227", "skeletal": {}, "materials": [], "icons": []}
for dest_name, ref_sk_path, skel_path, exp_morphs, slot_spec in SK_SPECS:
    fbx_file = FBX_SRC / f"{dest_name}.fbx"
    assert fbx_file.is_file(), f"Missing {fbx_file}"
    ref_sk = u.load_asset(ref_sk_path)
    skel   = u.load_asset(skel_path)
    assert ref_sk and skel, f"Missing ref_sk or skel for {dest_name}"

    dest_pkg = f"{PKG_ROOT}/{dest_name}"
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
    s_opt = opts.skeletal_mesh_import_data
    s_opt.set_editor_property("import_morph_targets", True)
    s_opt.set_editor_property("update_skeleton_reference_pose", False)
    s_opt.set_editor_property("preserve_smoothing_groups", True)
    s_opt.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_file))
    task.set_editor_property("destination_path", PKG_ROOT)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk = u.load_asset(dest_pkg)
    assert isinstance(sk, u.SkeletalMesh), f"Failed load {dest_pkg}"

    # Copy exact LODSettings, PhysicsAsset, PostProcessAnimBP & Bounds extensions from live reference!
    ref_lod = ref_sk.get_editor_property("lod_settings")
    sk.set_editor_property("lod_settings", ref_lod or DEFAULT_WEAPON_LOD)
    if ref_sk.get_editor_property("physics_asset") is not None:
        sk.set_editor_property("physics_asset", ref_sk.get_editor_property("physics_asset"))
    if ref_sk.get_editor_property("post_process_anim_blueprint") is not None:
        sk.set_editor_property("post_process_anim_blueprint", ref_sk.get_editor_property("post_process_anim_blueprint"))
    sk.set_editor_property("positive_bounds_extension", ref_sk.get_editor_property("positive_bounds_extension"))
    sk.set_editor_property("negative_bounds_extension", ref_sk.get_editor_property("negative_bounds_extension"))

    mats = list(sk.materials)
    assert len(mats) == len(slot_spec), f"{dest_name} slot count {len(mats)} != {len(slot_spec)}"
    for i, (sn, mi) in enumerate(slot_spec):
        mats[i].material_slot_name = u.Name(sn)
        mats[i].material_interface = mi
    sk.materials = mats

    if int(SK_SUB.get_lod_count(sk)) < 4:
        SK_SUB.regenerate_lod(sk, 4, True)

    assert E.save_loaded_asset(sk, False), f"Save failed {dest_name}"

    # Hard Bone-Parity & Zero-*.001 Regression Gate against live V10 reference!
    def inspect_bones(mesh_asset):
        act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
        comp = act.skeletal_mesh_component
        comp.set_skeletal_mesh_asset(mesh_asset)
        nb = int(comp.get_num_bones())
        bnames = [str(comp.get_bone_name(i)) for i in range(nb)]
        ACT_SUB.destroy_actor(act)
        return bnames

    ref_bones = inspect_bones(ref_sk)
    got_bones = inspect_bones(sk)
    bad_001   = [bn for bn in got_bones if bn.endswith("_001") or ".001" in bn]
    got_morphs = len(sk.get_all_morph_target_names())
    got_lods   = int(SK_SUB.get_lod_count(sk))
    got_skel   = sk.get_editor_property("skeleton").get_path_name()
    exp_skel   = skel.get_path_name()

    assert got_skel == exp_skel, f"{dest_name} skeleton mismatch {got_skel} != {exp_skel}"
    assert len(bad_001) == 0, f"{dest_name} extra *_001 bones: {bad_001}"
    assert got_bones == ref_bones, f"{dest_name} bone list mismatch! got={len(got_bones)} (root={got_bones[:2]}) ref={len(ref_bones)} (root={ref_bones[:2]})"
    assert got_morphs == exp_morphs, f"{dest_name} morphs {got_morphs} != {exp_morphs}"
    assert got_lods >= 4, f"{dest_name} lods {got_lods} < 4"
    receipt["skeletal"][dest_name] = {
        "pkg": dest_pkg,
        "skeleton": got_skel,
        "root_bone": got_bones[0] if got_bones else "",
        "bones": len(got_bones),
        "morphs": got_morphs,
        "lods": got_lods,
        "slots": [str(m.material_slot_name) for m in sk.materials],
    }
    u.log(f"SK_IMPORT_GATE_OK {dest_name} root={got_bones[0]} bones={len(got_bones)}/{len(ref_bones)} morphs={got_morphs}/{exp_morphs} lods={got_lods} slots={len(sk.materials)}")

receipt["materials"] = [m_master.get_path_name(), mi_body.get_path_name(), mi_mag.get_path_name(), m_core.get_path_name()]
receipt["icons"] = [t_icon_raw.get_path_name(), t_icon_framed.get_path_name()]
(PROD_DIR / "Model_R1" / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP3_UE5_IMPORT_ALL_DONE")
