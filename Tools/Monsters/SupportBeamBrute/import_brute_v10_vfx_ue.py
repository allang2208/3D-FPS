"""Headless UE 5.8 V10 Hit & Slam VFX Importer (/Game/Monsters/SupportBeamBrute/VFX/).

Imports upgraded 1024px textures, sculpted SM_SupportBeam_RockChunk & SM_SupportBeam_WoodSplinter,
and upgrades M_SupportBeam_{MineRock,SlamCrack,SlamWave,SlamDust} with DepthFade & PerInstanceRandom tint!
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute")
TEX_DIR = SRC / "VFX" / "Textures"
VFX_EXP = SRC / "Exports" / "VFX"
DEST_ROOT = "/Game/Monsters/SupportBeamBrute"
DEST_VFX = f"{DEST_ROOT}/VFX"
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SupportBeamBrute\V10_HitVFX_20261206\v10_vfx_import_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary

receipt = {"feature": "SupportBeamBrute_V10_HitVFX_20261206", "textures": {}, "materials": {}, "meshes": {}, "runtime_tested": False}


def save_asset(asset, retries: int = 6) -> None:
    for i in range(retries):
        if EAL.save_loaded_asset(asset, only_if_is_dirty=False):
            return
        if i + 1 < retries:
            time.sleep(1.2)
    raise RuntimeError(f"Failed saving {asset.get_path_name()}")


def node(mat, kind, **props):
    n = LIB.create_material_expression(mat, kind)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def wire(a, b, pin=None, output=""):
    names = [str(n) for n in LIB.get_material_expression_input_names(b)]
    if pin is None:
        pin = names[0]
    if pin not in names:
        pin = next((n for n in names if n.replace(" ", "") == pin.replace(" ", "")), pin)
    if not LIB.connect_material_expressions(a, output, b, pin):
        raise RuntimeError(f"Failed wiring {output} -> {pin} (avail: {names})")


def prop(n, mp, output=""):
    if not LIB.connect_material_property(n, output, mp):
        raise RuntimeError(f"Failed connecting property {mp}")


def import_tex(fname: str, is_srgb: bool, is_normal: bool = False, is_mask: bool = False, max_size: int = 1024):
    src = TEX_DIR / fname
    name = src.stem
    t = u.AssetImportTask()
    t.filename = str(src)
    t.destination_name = name
    t.destination_path = f"{DEST_VFX}/Textures"
    t.automated = True
    t.replace_existing = True
    t.save = False
    TOOLS.import_asset_tasks([t])
    tex = u.load_asset(f"{DEST_VFX}/Textures/{name}")
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("max_texture_size", max_size)
    if is_normal:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    elif is_mask:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    save_asset(tex)
    receipt["textures"][name] = tex.get_path_name()
    return tex


def create_or_reset_mat(name: str):
    pkg = f"{DEST_VFX}/{name}"
    m = u.load_asset(pkg)
    if not isinstance(m, u.Material):
        m = TOOLS.create_asset(name, DEST_VFX, u.Material, u.MaterialFactoryNew())
    else:
        LIB.delete_all_material_expressions(m)
    return m


def build_materials(texs: dict) -> dict:
    mats = {}

    # 1) M_SupportBeam_MineRock (Opaque PBR, InstancedStaticMesh, PerInstanceRandom subtle brightness variety)
    m_rock = create_or_reset_mat("M_SupportBeam_MineRock")
    m_rock.set_editor_property("used_with_instanced_static_meshes", True)
    s_bc = node(m_rock, u.MaterialExpressionTextureSample, texture=texs["rock_bc"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = node(m_rock, u.MaterialExpressionTextureSample, texture=texs["rock_orm"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_n = node(m_rock, u.MaterialExpressionTextureSample, texture=texs["rock_n"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    pir_r = node(m_rock, u.MaterialExpressionPerInstanceRandom)
    c_rlo = node(m_rock, u.MaterialExpressionConstant, r=0.72)
    c_rhi = node(m_rock, u.MaterialExpressionConstant, r=1.22)
    lerp_r = node(m_rock, u.MaterialExpressionLinearInterpolate)
    wire(c_rlo, lerp_r, "A")
    wire(c_rhi, lerp_r, "B")
    wire(pir_r, lerp_r, "Alpha")
    mul_rbc = node(m_rock, u.MaterialExpressionMultiply)
    wire(s_bc, mul_rbc, "A", "RGB")
    wire(lerp_r, mul_rbc, "B")
    prop(mul_rbc, u.MaterialProperty.MP_BASE_COLOR)
    prop(s_orm, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "R")
    prop(s_orm, u.MaterialProperty.MP_ROUGHNESS, "G")
    prop(s_orm, u.MaterialProperty.MP_METALLIC, "B")
    prop(s_n, u.MaterialProperty.MP_NORMAL, "RGB")
    LIB.recompile_material(m_rock)
    save_asset(m_rock)
    mats["rock"] = m_rock

    # 2) M_SupportBeam_SlamCrack (UE 5.8 Deferred Decal Translucent, high-relief cracked crater + FadeAlpha)
    m_cr = create_or_reset_mat("M_SupportBeam_SlamCrack")
    m_cr.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    m_cr.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    sc_bc = node(m_cr, u.MaterialExpressionTextureSample, texture=texs["crack_bc"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    sc_n = node(m_cr, u.MaterialExpressionTextureSample, texture=texs["crack_n"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    sc_m = node(m_cr, u.MaterialExpressionTextureSample, texture=texs["crack_mask"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    p_fade = node(m_cr, u.MaterialExpressionScalarParameter, parameter_name=u.Name("FadeAlpha"), default_value=1.0)
    mul_op = node(m_cr, u.MaterialExpressionMultiply)
    wire(sc_m, mul_op, "A", "R")
    wire(p_fade, mul_op, "B")
    c_rgh = node(m_cr, u.MaterialExpressionConstant, r=0.86)
    prop(sc_bc, u.MaterialProperty.MP_BASE_COLOR, "RGB")
    prop(sc_n, u.MaterialProperty.MP_NORMAL, "RGB")
    prop(c_rgh, u.MaterialProperty.MP_ROUGHNESS)
    prop(mul_op, u.MaterialProperty.MP_OPACITY)
    LIB.recompile_material(m_cr)
    save_asset(m_cr)
    mats["crack"] = m_cr

    # 3) M_SupportBeam_SlamWave (Translucent Unlit kinetic pulverized-stone dust shockwave ring + DepthFade)
    m_wv = create_or_reset_mat("M_SupportBeam_SlamWave")
    m_wv.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_wv.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_wv.set_editor_property("two_sided", True)
    sw_t = node(m_wv, u.MaterialExpressionTextureSample, texture=texs["wave"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    # Harmonize shockwave with warm limestone-ash dust (NOT bright sterile white!) & sharpen filament variation
    p_wcol = node(m_wv, u.MaterialExpressionVectorParameter, parameter_name=u.Name("WaveColor"), default_value=u.LinearColor(0.56, 0.51, 0.44, 1.0))
    p_wdark = node(m_wv, u.MaterialExpressionVectorParameter, parameter_name=u.Name("WaveDarkColor"), default_value=u.LinearColor(0.24, 0.21, 0.18, 1.0))
    p_wglow = node(m_wv, u.MaterialExpressionScalarParameter, parameter_name=u.Name("GlowScale"), default_value=0.85)
    p_wop = node(m_wv, u.MaterialExpressionScalarParameter, parameter_name=u.Name("WaveAlpha"), default_value=0.78)
    lerp_wcol = node(m_wv, u.MaterialExpressionLinearInterpolate)
    wire(p_wdark, lerp_wcol, "A", "RGB")
    wire(p_wcol, lerp_wcol, "B", "RGB")
    wire(sw_t, lerp_wcol, "Alpha", "R")
    mul_wlit = node(m_wv, u.MaterialExpressionMultiply)
    wire(lerp_wcol, mul_wlit, "A")
    wire(p_wglow, mul_wlit, "B")
    mul_wo = node(m_wv, u.MaterialExpressionMultiply)
    wire(sw_t, mul_wo, "A", "R")
    wire(p_wop, mul_wo, "B")
    df_w = node(m_wv, u.MaterialExpressionDepthFade, fade_distance_default=14.0)
    wire(mul_wo, df_w, "Opacity")
    prop(mul_wlit, u.MaterialProperty.MP_EMISSIVE_COLOR)
    prop(df_w, u.MaterialProperty.MP_OPACITY)
    LIB.recompile_material(m_wv)
    save_asset(m_wv)
    mats["wave"] = m_wv

    # 4) M_SupportBeam_SlamDust (Translucent ISM billowing stone-ash mine-dust puff w/ PerInstanceRandom tint + DepthFade)
    m_du = create_or_reset_mat("M_SupportBeam_SlamDust")
    m_du.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_du.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m_du.set_editor_property("two_sided", True)
    m_du.set_editor_property("used_with_instanced_static_meshes", True)
    sd_t = node(m_du, u.MaterialExpressionTextureSample, texture=texs["dust"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    p_dcol_a = node(m_du, u.MaterialExpressionVectorParameter, parameter_name=u.Name("DustTint"), default_value=u.LinearColor(0.68, 0.64, 0.58, 1.0))
    p_dcol_b = node(m_du, u.MaterialExpressionVectorParameter, parameter_name=u.Name("DustTintDark"), default_value=u.LinearColor(0.38, 0.36, 0.33, 1.0))
    pir_d = node(m_du, u.MaterialExpressionPerInstanceRandom)
    lerp_d = node(m_du, u.MaterialExpressionLinearInterpolate)
    wire(p_dcol_a, lerp_d, "A", "RGB")
    wire(p_dcol_b, lerp_d, "B", "RGB")
    wire(pir_d, lerp_d, "Alpha")
    mul_dbc = node(m_du, u.MaterialExpressionMultiply)
    wire(sd_t, mul_dbc, "A", "RGB")
    wire(lerp_d, mul_dbc, "B")
    # Subtle soft-scattered ash lift so billowing dust clouds read clearly with depth in dark mine tunnels
    c_em = node(m_du, u.MaterialExpressionConstant, r=0.22)
    mul_dem = node(m_du, u.MaterialExpressionMultiply)
    wire(mul_dbc, mul_dem, "A")
    wire(c_em, mul_dem, "B")
    c_drgh = node(m_du, u.MaterialExpressionConstant, r=0.96)
    picd = node(m_du, u.MaterialExpressionPerInstanceCustomData, const_default_value=1.0, data_index=0)
    p_dop = node(m_du, u.MaterialExpressionScalarParameter, parameter_name=u.Name("DustOpacity"), default_value=0.80)
    mul_da1 = node(m_du, u.MaterialExpressionMultiply)
    wire(sd_t, mul_da1, "A", "A")
    wire(picd, mul_da1, "B")
    mul_da2 = node(m_du, u.MaterialExpressionMultiply)
    wire(mul_da1, mul_da2, "A")
    wire(p_dop, mul_da2, "B")
    dfade = node(m_du, u.MaterialExpressionDepthFade, fade_distance_default=28.0)
    wire(mul_da2, dfade, "Opacity")
    prop(mul_dbc, u.MaterialProperty.MP_BASE_COLOR)
    prop(mul_dem, u.MaterialProperty.MP_EMISSIVE_COLOR)
    prop(c_drgh, u.MaterialProperty.MP_ROUGHNESS)
    prop(dfade, u.MaterialProperty.MP_OPACITY)
    LIB.recompile_material(m_du)
    save_asset(m_du)
    mats["dust"] = m_du

    for k, m in mats.items():
        receipt["materials"][k] = m.get_path_name()
        u.log(f"[V10_VFX_IMPORT] OK Mat {m.get_name()}")
    return mats


def import_vfx_mesh(fbx_name: str, asset_name: str, default_mat, slot_name: str) -> None:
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
    sd.convert_scene_unit = True
    sd.auto_generate_collision = False
    sd.import_uniform_scale = 1.0

    t = u.AssetImportTask()
    t.filename = str(VFX_EXP / fbx_name)
    t.destination_name = asset_name
    t.destination_path = DEST_VFX
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sm = u.load_asset(f"{DEST_VFX}/{asset_name}")
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"{asset_name} import failed")
    if default_mat is not None:
        new_mats = u.Array(u.StaticMaterial)
        nsm = u.StaticMaterial()
        nsm.set_editor_property("material_interface", default_mat)
        nsm.set_editor_property("material_slot_name", u.Name(slot_name))
        new_mats.append(nsm)
        sm.set_editor_property("static_materials", new_mats)
    save_asset(sm)
    bb = sm.get_bounding_box()
    receipt["meshes"][asset_name] = {
        "path": sm.get_path_name(),
        "size_cm": [round(float(bb.max.x - bb.min.x), 1), round(float(bb.max.y - bb.min.y), 1), round(float(bb.max.z - bb.min.z), 1)],
    }
    u.log(f"[V10_VFX_IMPORT] OK Mesh {asset_name}: {receipt['meshes'][asset_name]}")


def main() -> None:
    texs = {
        "rock_bc":    import_tex("T_SupportBeam_MineRock_BC.png",     True,  False, False, 1024),
        "rock_n":     import_tex("T_SupportBeam_MineRock_N.png",      False, True,  False, 1024),
        "rock_orm":   import_tex("T_SupportBeam_MineRock_ORM.png",    False, False, True,  1024),
        "crack_bc":   import_tex("T_SupportBeam_SlamCrack_BC.png",    True,  False, False, 1024),
        "crack_n":    import_tex("T_SupportBeam_SlamCrack_N.png",     False, True,  False, 1024),
        "crack_mask": import_tex("T_SupportBeam_SlamCrack_Mask.png",  False, False, True,  1024),
        "wave":       import_tex("T_SupportBeam_SlamWave.png",        False, False, True,  1024),
        "dust":       import_tex("T_SupportBeam_SlamDust.png",        True,  False, False, 1024),
    }
    mats = build_materials(texs)
    fresh_wood = u.load_asset(f"{DEST_ROOT}/Materials/M_SupportBeam_FreshWood")
    import_vfx_mesh("SM_SupportBeam_RockChunk.fbx", "SM_SupportBeam_RockChunk", mats["rock"], "M_SupportBeam_MineRock")
    import_vfx_mesh("SM_SupportBeam_WoodSplinter.fbx", "SM_SupportBeam_WoodSplinter", fresh_wood or mats["rock"], "M_SupportBeam_FreshWood")
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[V10_VFX_IMPORT] COMPLETE -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
