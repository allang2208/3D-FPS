# Ferro MK.IV, background UE asset authoring. No changes to the factory skeleton or shared attachments.
import os
import json
from pathlib import Path
import unreal as u
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"Build"))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Must run inside UnrealEditor-Cmd -run=pythonscript")


PROD_DIR=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R1'
TEX_SRC=PROD_DIR/'Textures'
ICON_SRC=PROD_DIR/'IconsOut'
PKG_ROOT='/Game/Weapons/DesertEagle/FerroMKIV_20261228'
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
# 1. IMPORT FERRO TEXTURE SETS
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
        # Use TC_BC7 (high-precision 8-bit BC7) instead of blocky 4-bit DXT1 so fine display text and grip highlights stay razor-crisp!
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



def read_set(label):
    prefix='T_Ferro_'+label+'_'
    return [import_tex(TEX_SRC/(prefix+suffix+'.png'),PKG_TEX,prefix+suffix,kind)
        for suffix,kind in [('BC','BC'),('ORM','ORM'),('N_DX','N')]]
shell=read_set('Shell')
hardware=read_set('Hardware')
diamond=read_set('Shell_Diamond')
dots=read_set('Shell_QuickDot')
t_body_bc,t_body_orm,t_body_n=shell
def emission(label):
    name='T_Ferro_'+label+'_Emissive'
    return import_tex(TEX_SRC/(name+'.png'),PKG_TEX,name,'BC')
screen=emission('Shell')
dark=emission('Hardware')
ICON_STEM = "ue_desert_eagle_receiver_de50_ferro_mkiv"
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


m_master = create_or_reset_material(PKG_MAT, "M_DE50_Ferro_Master")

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


p_em=L.create_material_expression(m_master,u.MaterialExpressionTextureSampleParameter2D,-520,1000)
p_em.set_editor_property('parameter_name','EmissionTex')
p_em.set_editor_property('texture',screen)
p_em.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_COLOR)
glow=L.create_material_expression(m_master,u.MaterialExpressionMultiply,-150,1000)
glow.set_editor_property('const_b',2.0)
assert L.connect_material_expressions(p_em,'RGB',glow,'A')
assert L.connect_material_property(glow,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
L.recompile_material(m_master)
assert E.save_loaded_asset(m_master, False)


def create_mi(name: str, bc_tex, orm_tex, n_tex, em_tex):
    full = f"{PKG_MAT}/{name}"
    if E.does_asset_exist(full):
        mi = u.load_asset(full)
    else:
        mi = AT.create_asset(name, PKG_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi, m_master)
    L.set_material_instance_texture_parameter_value(mi, "BaseColorTex", bc_tex)
    L.set_material_instance_texture_parameter_value(mi, "ORMTex", orm_tex)
    L.set_material_instance_texture_parameter_value(mi, "NormalTex", n_tex)
    L.set_material_instance_texture_parameter_value(mi,"EmissionTex",em_tex)
    L.update_material_instance(mi)
    assert E.save_loaded_asset(mi, False)
    return mi



mi_body=create_mi('MI_DE50_Ferro_Shell',*shell,screen)
mi_mag=create_mi('MI_DE50_Ferro_Hardware',*hardware,dark)
mi_diamond=create_mi('MI_DE50_Ferro_Diamond',*diamond,screen)
mi_dots=create_mi('MI_DE50_Ferro_QuickDot',*dots,screen)
# Geometry is published separately by Game_R2 (static parts) and Game_R6/F (rigs).
