"""UE 5.8 Headless (-NullRHI) Importer (V3 High-Craft PBR + 3 Meshy Dolls + Grand Parasol)
for HedgeMaze Exclusive Event #19 「午夜无人茶会 (`phantomTeaParty`)」.

Imports:
  - 24 Calibrated PBR Textures (8 sets x BC 2K sRGB / N 2K DirectX / ORM 1K Masks; NeverStream=False, VT=False)
    under /Game/Dungeons/HedgeMaze/PhantomTeaParty/Textures/
  - 8 Texture-Driven SM6 PBR Materials + 5 Specialized VFX/Accent Materials
    under /Game/Dungeons/HedgeMaze/PhantomTeaParty/Materials/
  - 9 Modular Meshes under /Game/Dungeons/HedgeMaze/PhantomTeaParty/Meshes/:
      * SM_HM_PTP_GazeboPavilion        (Nanite=True,  4 KBoxElem simple collision)
      * SM_HM_PTP_BanquetTableAndChairs (Nanite=True,  5 KBoxElem simple collision)
      * SM_HM_PTP_GuestBodies           (Nanite=True,  NoCollision, 3 Meshy hero bodies)
      * SM_HM_PTP_TeaServiceIntact      (Non-Nanite, 3-LOD via import_lod, NoCollision)
      * SM_HM_PTP_GuestHead_Matron      (Non-Nanite, 3-LOD via import_lod, NoCollision)
      * SM_HM_PTP_GuestHead_Lady        (Non-Nanite, 3-LOD via import_lod, NoCollision)
      * SM_HM_PTP_GuestHead_Baron       (Non-Nanite, 3-LOD via import_lod, NoCollision)
      * SM_HM_PTP_CandleFlames          (Non-Nanite, NoCollision)
      * SM_HM_PTP_TeaSteam              (Non-Nanite, NoCollision)
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

V3_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PhantomTeaParty/V3")
TEX_DIR  = V3_ROOT / "Textures"
FBX_DIR  = V3_ROOT / "FBX"
PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261226-PhantomTeaParty-V3")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT  = PROD_DIR / "phantom_tea_party_v3_ue5_receipt.json"

DST_TEX  = "/Game/Dungeons/HedgeMaze/PhantomTeaParty/Textures"
DST_MAT  = "/Game/Dungeons/HedgeMaze/PhantomTeaParty/Materials"
DST_MESH = "/Game/Dungeons/HedgeMaze/PhantomTeaParty/Meshes"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mat_lib  = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = lib.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Failed to load UE asset: {path}")
    return obj


# ---------------------------------------------------------------------------
# 1. Texture Import (2K BC / 2K DX Normal / 1K ORM; Streaming=True, VT=False)
# ---------------------------------------------------------------------------
def import_texture(png_path: Path, asset_name: str, kind: str) -> tuple[u.Texture2D, dict]:
    if not png_path.exists():
        raise FileNotFoundError(png_path)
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
    if kind == "BC":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD)
    elif kind == "N":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
        try:
            tex.set_editor_property("flip_green_channel", False)  # Already DirectX -Y!
        except Exception:
            pass
    elif kind == "ORM":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD)

    tex.set_editor_property("never_stream", False)
    try:
        tex.set_editor_property("virtual_texture_streaming", False)
    except Exception:
        pass
    tex.modify()
    if not lib.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving texture {tex.get_path_name()}")
    info = {
        "asset": tex.get_path_name(),
        "kind": kind,
        "srgb": bool(tex.get_editor_property("srgb")),
        "never_stream": bool(tex.get_editor_property("never_stream")),
        "vt": bool(tex.get_editor_property("virtual_texture_streaming")),
    }
    print(f"[PTP_V3_TEX] {asset_name} ({kind}) saved", flush=True)
    return tex, info


# ---------------------------------------------------------------------------
# 2. Clean SM6 Texture-Driven PBR Material Builder
# ---------------------------------------------------------------------------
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
    print(f"[PTP_V3_MAT] {mat.get_path_name()} saved ({label})", flush=True)
    return mat


def build_pbr_tex_material(
    mat_name: str,
    tex_bc: u.Texture2D,
    tex_n: u.Texture2D,
    tex_orm: u.Texture2D,
    nanite: bool = True,
    use_vc_ao: bool = False,
    velvet_fresnel: float = 0.0,
    spec_default: float = 0.45,
) -> u.Material:
    """Author a crisp SM6 zero-error PBR material sampling BC (Color), N (Normal DX), ORM (R=AO, G=Rough, B=Metal)."""
    mat = make_mat(mat_name, u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, nanite)

    s_bc = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -240)
    s_bc.set_editor_property("texture", tex_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    s_n = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 0)
    s_n.set_editor_property("texture", tex_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    s_orm = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 240)
    s_orm.set_editor_property("texture", tex_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    # Optional gentle Fresnel velvet sheen boost for parasol canopy & tufted velvet
    bc_out_node = s_bc
    bc_out_pin  = "RGB"
    if velvet_fresnel > 0.001:
        n_fr = mat_lib.create_material_expression(mat, u.MaterialExpressionFresnel, -620, -420)
        n_fr.set_editor_property("exponent", 3.4)
        n_fr.set_editor_property("base_reflect_fraction", 0.02)
        n_sc = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -460, -420)
        n_sc.set_editor_property("r", velvet_fresnel)
        n_mul = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -320, -380)
        assert mat_lib.connect_material_expressions(n_fr, "", n_mul, "A")
        assert mat_lib.connect_material_expressions(n_sc, "", n_mul, "B")
        n_one = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -320, -290)
        n_one.set_editor_property("r", 1.0)
        n_add = mat_lib.create_material_expression(mat, u.MaterialExpressionAdd, -200, -340)
        assert mat_lib.connect_material_expressions(n_one, "", n_add, "A")
        assert mat_lib.connect_material_expressions(n_mul, "", n_add, "B")
        n_bc_m = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -80, -260)
        assert mat_lib.connect_material_expressions(s_bc, "RGB", n_bc_m, "A")
        assert mat_lib.connect_material_expressions(n_add, "", n_bc_m, "B")
        bc_out_node = n_bc_m
        bc_out_pin  = ""

    # Combine ORM.R with optional baked BVH cavity vertex color AO
    ao_node = s_orm
    ao_pin  = "R"
    if use_vc_ao:
        n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -620, 460)
        n_lo = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -460, 440)
        n_lo.set_editor_property("r", 0.48)
        n_hi = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -460, 510)
        n_hi.set_editor_property("r", 1.0)
        n_lrp = mat_lib.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -300, 460)
        assert mat_lib.connect_material_expressions(n_lo, "", n_lrp, "A")
        assert mat_lib.connect_material_expressions(n_hi, "", n_lrp, "B")
        assert mat_lib.connect_material_expressions(n_vc, "B", n_lrp, "Alpha")
        n_ao_m = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -140, 340)
        assert mat_lib.connect_material_expressions(s_orm, "R", n_ao_m, "A")
        assert mat_lib.connect_material_expressions(n_lrp, "", n_ao_m, "B")
        ao_node = n_ao_m
        ao_pin  = ""

    n_spec = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -180, 120)
    n_spec.set_editor_property("r", spec_default)

    assert mat_lib.connect_material_property(bc_out_node, bc_out_pin, u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
    assert mat_lib.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(n_spec, "", u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(ao_node, ao_pin, u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return save_mat(mat, f"PBR Textured ({tex_bc.get_name()})")


def mk_custom(mat, desc: str, code: str, in_names: list[str], out_defs: list[tuple[str, object]], x=-320, y=-60):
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


def build_specialized_vfx_materials() -> dict[str, u.Material]:
    out = {}

    # 1) Glossy Blood-Ruby Midnight Tea
    m_tea = make_mat("M_HM_PTP_CrimsonTea", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, False)
    n_uv = mat_lib.create_material_expression(m_tea, u.MaterialExpressionTextureCoordinate, -760, -140)
    n_t  = mat_lib.create_material_expression(m_tea, u.MaterialExpressionTime, -760, -40)
    code = r'''
float2 d = frac(UV) - 0.5;
float r = length(d) * 6.0;
float rip = sin(r * 6.0 - T * 2.5) * 0.065 * exp(-r * 0.45);
float pulse = 0.84 + 0.16 * sin(T * 1.9);
OutNormal   = normalize(float3(d.x * rip, d.y * rip, 1.0));
OutEmissive = float3(0.40, 0.022, 0.030) * pulse;
OutRough    = 0.04;
OutSpec     = 0.92;
return float3(0.24, 0.012, 0.018);
'''
    c = mk_custom(m_tea, "HM_PTP_CrimsonTea_V3", code, ["UV", "T"], [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutEmissive", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(n_uv, "", c, "UV")
    assert mat_lib.connect_material_expressions(n_t, "", c, "T")
    assert mat_lib.connect_material_property(c, "return", u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutEmissive", u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert mat_lib.connect_material_property(c, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec", u.MaterialProperty.MP_SPECULAR)
    out["CrimsonTea"] = save_mat(m_tea, "Glossy Blood-Ruby Midnight Tea")

    # 2) Pale Moonlight Gazebo Roses
    m_rose = make_mat("M_HM_PTP_PaleRose", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, True)
    n_vc = mat_lib.create_material_expression(m_rose, u.MaterialExpressionVertexColor, -760, -40)
    n_t  = mat_lib.create_material_expression(m_rose, u.MaterialExpressionTime, -760, 80)
    code = r'''
float ao = lerp(0.44, 1.0, saturate(VC.b));
float breath = 0.78 + 0.22 * sin(T * 1.4);
float3 col = lerp(float3(0.36, 0.14, 0.18), float3(0.70, 0.60, 0.62), ao);
OutEmissive = float3(0.09, 0.14, 0.16) * ao * breath;
OutRough    = 0.62;
OutAO       = ao;
return saturate(col);
'''
    c = mk_custom(m_rose, "HM_PTP_PaleRose_V3", code, ["VC", "T"], [
        ("OutEmissive", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(n_vc, "", c, "VC")
    assert mat_lib.connect_material_expressions(n_t, "", c, "T")
    assert mat_lib.connect_material_property(c, "return", u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutEmissive", u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert mat_lib.connect_material_property(c, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    out["PaleRose"] = save_mat(m_rose, "Opaque Nanite Pale Nocturnal Roses")

    # 3) Dark Nocturnal Rose Foliage
    m_leaf = make_mat("M_HM_PTP_RoseFoliage", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, True)
    n_vc = mat_lib.create_material_expression(m_leaf, u.MaterialExpressionVertexColor, -760, -40)
    code = r'''
float ao = lerp(0.42, 1.0, saturate(VC.b));
float3 col = lerp(float3(0.025, 0.055, 0.032), float3(0.075, 0.155, 0.088), ao);
OutRough = 0.56;
OutSpec  = 0.36;
OutAO    = ao;
return saturate(col);
'''
    c = mk_custom(m_leaf, "HM_PTP_RoseFoliage_V3", code, ["VC"], [
        ("OutRough", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    assert mat_lib.connect_material_expressions(n_vc, "", c, "VC")
    assert mat_lib.connect_material_property(c, "return", u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(c, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec", u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    out["RoseFoliage"] = save_mat(m_leaf, "Opaque Nanite Nocturnal Rose Foliage")

    # 4) Glowing WPO-Flickering Teardrop Candle Flame (ACES warm amber-gold!)
    m_flm = make_mat("M_HM_PTP_CandleFlame", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_UNLIT, False, False)
    n_vc = mat_lib.create_material_expression(m_flm, u.MaterialExpressionVertexColor, -780, -120)
    n_t  = mat_lib.create_material_expression(m_flm, u.MaterialExpressionTime, -780, 20)
    code = r'''
float h = saturate(VC.r);
float ph = VC.g * 19.7;
float flick = 0.86 + 0.14 * sin(T * 9.5 + ph) * cos(T * 14.3 + ph * 1.7);
float3 rootCol = float3(0.28, 0.38, 0.90) * 1.3;
float3 coreCol = float3(1.00, 0.72, 0.22) * 3.1;
float3 tipCol  = float3(1.00, 0.24, 0.02) * 2.2;
float3 col = lerp(rootCol, coreCol, smoothstep(0.0, 0.22, h));
col = lerp(col, tipCol, smoothstep(0.30, 0.92, h));
col *= flick;
float swayX = sin(T * 6.8 + ph) * 0.60 * h * h;
float swayY = cos(T * 5.4 + ph * 1.3) * 0.50 * h * h;
float stretchZ = sin(T * 11.2 + ph * 0.7) * 0.40 * h;
OutWPO = float3(swayX, swayY, stretchZ);
return col;
'''
    c = mk_custom(m_flm, "HM_PTP_CandleFlame_V3", code, ["VC", "T"], [("OutWPO", u.CustomMaterialOutputType.CMOT_FLOAT3)])
    assert mat_lib.connect_material_expressions(n_vc, "", c, "VC")
    assert mat_lib.connect_material_expressions(n_t, "", c, "T")
    assert mat_lib.connect_material_property(c, "return", u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert mat_lib.connect_material_property(c, "OutWPO", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    out["CandleFlame"] = save_mat(m_flm, "Unlit Glowing WPO Candle Flame")

    # 5) Fog-Free Translucent Rising Crimson-Ivory Tea Steam
    m_stm = make_mat("M_HM_PTP_TeaSteam", u.BlendMode.BLEND_TRANSLUCENT, u.MaterialShadingModel.MSM_UNLIT, True, False)
    for fp in ("use_translucency_vertex_fog", "compute_fog_per_pixel", "apply_cloud_fogging"):
        try:
            m_stm.set_editor_property(fp, False)
        except Exception:
            pass
    n_uv = mat_lib.create_material_expression(m_stm, u.MaterialExpressionTextureCoordinate, -820, -140)
    n_t  = mat_lib.create_material_expression(m_stm, u.MaterialExpressionTime, -820, -20)
    n_vc = mat_lib.create_material_expression(m_stm, u.MaterialExpressionVertexColor, -820, 100)
    code = r'''
float ph = VC.g * 9.3;
float uEdge = sin(saturate(UV.x) * 3.14159);
float vFade = smoothstep(0.0, 0.22, UV.y) * (1.0 - smoothstep(0.55, 1.0, UV.y));
float w1 = 0.5 + 0.5 * sin((UV.y * 5.5 - T * 1.15) + sin(UV.x * 4.0 + ph) * 1.4);
float w2 = 0.5 + 0.5 * cos((UV.y * 8.2 - T * 1.65) - UV.x * 3.5 + ph * 1.7);
float wisp = saturate(w1 * 0.6 + w2 * 0.4);
float op = saturate(uEdge * uEdge * vFade * wisp * 0.36);
float3 col = lerp(float3(0.95, 0.36, 0.40), float3(0.78, 0.72, 0.74), saturate(UV.y * 1.35)) * 0.65;
OutOpacity = op;
return col;
'''
    c = mk_custom(m_stm, "HM_PTP_TeaSteam_V3", code, ["UV", "T", "VC"], [("OutOpacity", u.CustomMaterialOutputType.CMOT_FLOAT1)])
    assert mat_lib.connect_material_expressions(n_uv, "", c, "UV")
    assert mat_lib.connect_material_expressions(n_t, "", c, "T")
    assert mat_lib.connect_material_expressions(n_vc, "", c, "VC")
    assert mat_lib.connect_material_property(c, "return", u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert mat_lib.connect_material_property(c, "OutOpacity", u.MaterialProperty.MP_OPACITY)
    out["TeaSteam"] = save_mat(m_stm, "Translucent Rising Tea Steam")

    return out


# ---------------------------------------------------------------------------
# 3. Static Mesh Import + Offline 3-LOD Import + Analytical KBoxElem Collision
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
    kboxes: list | None = None,
    lod_fbxs: list[Path] | None = None,
) -> dict:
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
    try:
        opts.static_mesh_import_data.reorder_material_to_fbx_order = True
    except Exception:
        pass
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{DST_MESH}/{asset_name}")
    # Prune any leftover unused V2 material slots before binding V3 slots!
    if hasattr(mesh_sub, "remove_unused_material_slots"):
        try:
            mesh_sub.remove_unused_material_slots(sm)
        except Exception:
            pass
    bound = []
    for i, smat in enumerate(sm.get_editor_property("static_materials")):
        imp_name = ""
        try:
            imp_name = str(smat.get_editor_property("imported_material_slot_name"))
        except Exception:
            pass
        sname = str(smat.get_editor_property("material_slot_name"))
        m_obj = None
        for cand in (imp_name, sname):
            if not cand or cand == "None":
                continue
            m_obj = slot_map.get(cand)
            if m_obj is None:
                for k, v in slot_map.items():
                    if k.lower() in cand.lower():
                        m_obj = v
                        break
            if m_obj is not None:
                break
        if m_obj is None:
            raise RuntimeError(f"Unbound slot imp='{imp_name}' name='{sname}' on {asset_name}")
        sm.set_material(i, m_obj)
        bound.append(f"{imp_name or sname}={m_obj.get_name()}")

    # Nanite config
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

    # Offline Blender-decimated LOD1 & LOD2 import for Non-Nanite dynamic/small meshes!
    if lod_fbxs and not nanite:
        for li, lpath in enumerate(lod_fbxs, start=1):
            if not lpath.exists():
                raise FileNotFoundError(lpath)
            ok = mesh_sub.import_lod(sm, li, str(lpath))
            if ok < 0:
                raise RuntimeError(f"import_lod failed for {asset_name} LOD{li} ({lpath})")
        # Configure sensible screen sizes so LOD0 stays sharp close-up and smoothly drops at mid/far distance!
        try:
            sm.set_editor_property("auto_compute_lod_screen_size", False)
            mesh_sub.set_lod_screen_sizes(sm, [1.0, 0.28, 0.11])
        except Exception:
            pass

    # Analytical KBoxElem collision (Server + Client identical!)
    mesh_sub.remove_collisions(sm)
    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if kboxes:
        agg = bs.get_editor_property("agg_geom")
        agg.set_editor_property("box_elems", kboxes)
        bs.set_editor_property("agg_geom", agg)
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", bs)
    else:
        for sec in range(sm.get_num_sections(0)):
            mesh_sub.enable_section_collision(sm, False, 0, sec)

    sm.modify()
    if hasattr(sm, "post_edit_change"):
        sm.post_edit_change()
    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {sm.get_path_name()}")

    lod_cnt = int(mesh_sub.get_lod_count(sm))
    lod_tris = [int(sm.get_num_triangles(li)) for li in range(lod_cnt)]
    n_boxes = len(sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"))
    info = {
        "asset": sm.get_path_name(),
        "nanite": bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "lod_count": lod_cnt,
        "lod_tris": lod_tris,
        "collision_boxes": n_boxes,
        "slots": bound,
    }
    print(f"[PTP_V3_MESH] {asset_name}: nanite={info['nanite']} lods={lod_tris} boxes={n_boxes} slots={bound}", flush=True)
    return info


def main():
    import sys
    fast_patch = "--patch-meshes" in sys.argv
    if fast_patch:
        mats = {
            "ParasolCanopy":   must_load(f"{DST_MAT}/M_HM_PTP_ParasolCanopy"),
            "Tablecloth":      must_load(f"{DST_MAT}/M_HM_PTP_Tablecloth"),
            "CarvedWood":      must_load(f"{DST_MAT}/M_HM_PTP_CarvedWood"),
            "TuftedVelvet":    must_load(f"{DST_MAT}/M_HM_PTP_TuftedVelvet"),
            "TeaServiceAtlas": must_load(f"{DST_MAT}/M_HM_PTP_TeaServiceAtlas"),
            "GuestLady":       must_load(f"{DST_MAT}/M_HM_PTP_GuestLady"),
            "GuestBaron":      must_load(f"{DST_MAT}/M_HM_PTP_GuestBaron"),
            "GuestMatron":     must_load(f"{DST_MAT}/M_HM_PTP_GuestMatron"),
            "CrimsonTea":      must_load(f"{DST_MAT}/M_HM_PTP_CrimsonTea"),
            "PaleRose":        must_load(f"{DST_MAT}/M_HM_PTP_PaleRose"),
            "RoseFoliage":     must_load(f"{DST_MAT}/M_HM_PTP_RoseFoliage"),
            "CandleFlame":     must_load(f"{DST_MAT}/M_HM_PTP_CandleFlame"),
            "TeaSteam":        must_load(f"{DST_MAT}/M_HM_PTP_TeaSteam"),
            "CryptArchStone":  must_load("/Game/Dungeons/HedgeMaze/HiddenPassage/Materials/M_HM_HP_CryptArchStone"),
            "GateAshlar":      must_load("/Game/Dungeons/HedgeMaze/PlanA22/Materials/M_HM_A22_Ashlar"),
            "ForgedGothicIron":must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_ForgedGothicIron"),
            "VineBark":        must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V11_NaturalVineBark"),
            "CandleWick":      must_load("/Game/Dungeons/HedgeMaze/LanternHuskWorkbench/Materials/MI_HM_LHW_CandleWick"),
        }
        mats["GoldTrim"]         = mats["TeaServiceAtlas"]
        mats["AntiqueBrass"]     = mats["TeaServiceAtlas"]
        mats["TarnishedSilver"]  = mats["TeaServiceAtlas"]
        mats["CrackedPorcelain"] = mats["TeaServiceAtlas"]
        mats["BenchWax"]         = mats["TeaServiceAtlas"]
        mats["LaceTablecloth"]   = mats["Tablecloth"]
        mats["OxbloodVelvet"]    = mats["TuftedVelvet"]
        tbl_boxes = [
            make_kbox(0.0, 0.0, 50.0, 126.0, 126.0, 76.0, yaw_deg=0.0),
            make_kbox(0.0, 105.0, 66.0, 56.0, 58.0, 108.0, yaw_deg=-90.0),
            make_kbox(-106.0, 0.0, 66.0, 58.0, 56.0, 108.0, yaw_deg=0.0),
            make_kbox(0.0, -101.0, 66.0, 56.0, 58.0, 108.0, yaw_deg=90.0),
            make_kbox(115.0, -4.0, 66.0, 56.0, 56.0, 108.0, yaw_deg=194.0),
        ]
        m_tbl = import_mesh(FBX_DIR / "SM_HM_PTP_BanquetTableAndChairs.fbx", "SM_HM_PTP_BanquetTableAndChairs", mats, nanite=True, kboxes=tbl_boxes)
        m_tea = import_mesh(FBX_DIR / "SM_HM_PTP_TeaServiceIntact.fbx", "SM_HM_PTP_TeaServiceIntact", mats, nanite=False, kboxes=None, lod_fbxs=[FBX_DIR / "SM_HM_PTP_TeaServiceIntact_LOD1.fbx", FBX_DIR / "SM_HM_PTP_TeaServiceIntact_LOD2.fbx"])
        m_bar = import_mesh(FBX_DIR / "SM_HM_PTP_GuestHead_Baron.fbx", "SM_HM_PTP_GuestHead_Baron", mats, nanite=True, kboxes=None, lod_fbxs=[FBX_DIR / "SM_HM_PTP_GuestHead_Baron_LOD1.fbx", FBX_DIR / "SM_HM_PTP_GuestHead_Baron_LOD2.fbx"])
        assert m_tea["lod_count"] == 3 and m_bar["lod_count"] == 3
        print("PTP_V3_FAST_PATCH_OK", m_tbl["lod_tris"], m_tea["lod_tris"], m_bar["lod_tris"], flush=True)
        return

    # 1) Import all 8 PBR texture sets (24 textures)
    tex_sets = {}
    tex_receipts = []
    for base in (
        "ParasolCanopy", "Tablecloth", "CarvedWood", "TuftedVelvet",
        "TeaServiceAtlas", "GuestLady", "GuestBaron", "GuestMatron",
    ):
        t_bc, r_bc   = import_texture(TEX_DIR / f"T_HM_PTP_{base}_BC.png",  f"T_HM_PTP_{base}_BC",  "BC")
        t_n,  r_n    = import_texture(TEX_DIR / f"T_HM_PTP_{base}_N.png",   f"T_HM_PTP_{base}_N",   "N")
        t_orm, r_orm = import_texture(TEX_DIR / f"T_HM_PTP_{base}_ORM.png", f"T_HM_PTP_{base}_ORM", "ORM")
        tex_sets[base] = (t_bc, t_n, t_orm)
        tex_receipts.extend([r_bc, r_n, r_orm])

    # 2) Author 8 texture-driven SM6 PBR materials + 5 specialized VFX materials
    mats = {
        "ParasolCanopy":   build_pbr_tex_material("M_HM_PTP_ParasolCanopy",   *tex_sets["ParasolCanopy"],   nanite=True, use_vc_ao=True,  velvet_fresnel=0.35, spec_default=0.38),
        "Tablecloth":      build_pbr_tex_material("M_HM_PTP_Tablecloth",      *tex_sets["Tablecloth"],      nanite=True, use_vc_ao=True,  velvet_fresnel=0.10, spec_default=0.32),
        "CarvedWood":      build_pbr_tex_material("M_HM_PTP_CarvedWood",      *tex_sets["CarvedWood"],      nanite=True, use_vc_ao=True,  velvet_fresnel=0.00, spec_default=0.50),
        "TuftedVelvet":    build_pbr_tex_material("M_HM_PTP_TuftedVelvet",    *tex_sets["TuftedVelvet"],    nanite=True, use_vc_ao=True,  velvet_fresnel=0.42, spec_default=0.34),
        "TeaServiceAtlas": build_pbr_tex_material("M_HM_PTP_TeaServiceAtlas", *tex_sets["TeaServiceAtlas"], nanite=True, use_vc_ao=True,  velvet_fresnel=0.00, spec_default=0.58),
        "GuestLady":       build_pbr_tex_material("M_HM_PTP_GuestLady",       *tex_sets["GuestLady"],       nanite=True, use_vc_ao=False, velvet_fresnel=0.18, spec_default=0.45),
        "GuestBaron":      build_pbr_tex_material("M_HM_PTP_GuestBaron",      *tex_sets["GuestBaron"],      nanite=True, use_vc_ao=False, velvet_fresnel=0.14, spec_default=0.45),
        "GuestMatron":     build_pbr_tex_material("M_HM_PTP_GuestMatron",     *tex_sets["GuestMatron"],     nanite=True, use_vc_ao=False, velvet_fresnel=0.18, spec_default=0.45),
    }
    mats.update(build_specialized_vfx_materials())

    # Approved shared HedgeMaze materials (+0 MB extra VRAM)
    mats["CryptArchStone"]   = must_load("/Game/Dungeons/HedgeMaze/HiddenPassage/Materials/M_HM_HP_CryptArchStone")
    mats["GateAshlar"]       = must_load("/Game/Dungeons/HedgeMaze/PlanA22/Materials/M_HM_A22_Ashlar")
    mats["ForgedGothicIron"] = must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_ForgedGothicIron")
    mats["VineBark"]         = must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V11_NaturalVineBark")
    mats["CandleWick"]       = must_load("/Game/Dungeons/HedgeMaze/LanternHuskWorkbench/Materials/MI_HM_LHW_CandleWick")
    # Safe aliases for any residual unused V2 slot names during in-place StaticMesh reimport
    mats["GoldTrim"]         = mats["TeaServiceAtlas"]
    mats["AntiqueBrass"]     = mats["TeaServiceAtlas"]
    mats["TarnishedSilver"]  = mats["TeaServiceAtlas"]
    mats["CrackedPorcelain"] = mats["TeaServiceAtlas"]
    mats["BenchWax"]         = mats["TeaServiceAtlas"]
    mats["LaceTablecloth"]   = mats["Tablecloth"]
    mats["OxbloodVelvet"]    = mats["TuftedVelvet"]

    # 3) Import all 9 modular meshes w/ Nanite/3-LOD & analytical KBoxElem collisions
    mesh_receipts = []

    # 3.1 Grand Parasol Pavilion + Octagonal Dais (Nanite=True, 4 analytical boxes: dais + NW plinth + 2 urns)
    pav_boxes = [
        make_kbox(0.0, 0.0, 5.5, 315.0, 315.0, 12.5, yaw_deg=22.5),      # Octagonal dais walkable step
        make_kbox(-104.6, 104.6, 130.0, 48.0, 48.0, 240.0, yaw_deg=135), # NW counterweight plinth + mast
        make_kbox(104.6, 104.6, 44.0, 38.0, 38.0, 72.0, yaw_deg=45),     # NE rose urn pedestal
        make_kbox(-104.6, -104.6, 44.0, 38.0, 38.0, 72.0, yaw_deg=225),  # SW rose urn pedestal
    ]
    mesh_receipts.append(import_mesh(FBX_DIR / "SM_HM_PTP_GazeboPavilion.fbx", "SM_HM_PTP_GazeboPavilion", mats, nanite=True, kboxes=pav_boxes))

    # 3.2 Carved Round Table + 4 Victorian Salon Chairs + Lady's Parasol (Nanite=True, 5 analytical boxes)
    tbl_boxes = [
        make_kbox(0.0, 0.0, 50.0, 126.0, 126.0, 76.0, yaw_deg=0.0),      # Banquet table
        make_kbox(0.0, 105.0, 66.0, 56.0, 58.0, 108.0, yaw_deg=-90.0),   # North Matron chair
        make_kbox(-106.0, 0.0, 66.0, 58.0, 56.0, 108.0, yaw_deg=0.0),    # West Lady chair
        make_kbox(0.0, -101.0, 66.0, 56.0, 58.0, 108.0, yaw_deg=90.0),   # South Baron chair
        make_kbox(115.0, -4.0, 66.0, 56.0, 56.0, 108.0, yaw_deg=194.0),  # East pulled-out 4th chair
    ]
    mesh_receipts.append(import_mesh(FBX_DIR / "SM_HM_PTP_BanquetTableAndChairs.fbx", "SM_HM_PTP_BanquetTableAndChairs", mats, nanite=True, kboxes=tbl_boxes))

    # 3.3 Combined 3 Meshy Seated Guest Bodies (Nanite=True, NoCollision)
    mesh_receipts.append(import_mesh(FBX_DIR / "SM_HM_PTP_GuestBodies.fbx", "SM_HM_PTP_GuestBodies", mats, nanite=True, kboxes=None))

    # 3.4 Tea Service + 6 Floating Candles (Non-Nanite, verified 3-LOD, NoCollision)
    mesh_receipts.append(import_mesh(
        FBX_DIR / "SM_HM_PTP_TeaServiceIntact.fbx", "SM_HM_PTP_TeaServiceIntact", mats, nanite=False, kboxes=None,
        lod_fbxs=[FBX_DIR / "SM_HM_PTP_TeaServiceIntact_LOD1.fbx", FBX_DIR / "SM_HM_PTP_TeaServiceIntact_LOD2.fbx"],
    ))

    # 3.5 Three Unique Swiveling Meshy Porcelain Heads (Nanite=True opaque rigid 13k..20k tris + 3-LOD fallback, NoCollision)
    for role in ("Matron", "Lady", "Baron"):
        nm = f"SM_HM_PTP_GuestHead_{role}"
        mesh_receipts.append(import_mesh(
            FBX_DIR / f"{nm}.fbx", nm, mats, nanite=True, kboxes=None,
            lod_fbxs=[FBX_DIR / f"{nm}_LOD1.fbx", FBX_DIR / f"{nm}_LOD2.fbx"],
        ))

    # 3.6 Candle Flames & Rising Tea Steam (Non-Nanite, NoCollision)
    mesh_receipts.append(import_mesh(FBX_DIR / "SM_HM_PTP_CandleFlames.fbx", "SM_HM_PTP_CandleFlames", mats, nanite=False, kboxes=None))
    mesh_receipts.append(import_mesh(FBX_DIR / "SM_HM_PTP_TeaSteam.fbx", "SM_HM_PTP_TeaSteam", mats, nanite=False, kboxes=None))

    # Assert strict gates!
    for m in mesh_receipts:
        if any(k in m["asset"] for k in ("TeaServiceIntact", "GuestHead_")):
            assert m["lod_count"] == 3, f"Expected 3 LODs on {m['asset']}, got {m['lod_count']}"
    for t in tex_receipts:
        assert not t["never_stream"] and not t["vt"], f"Streaming gate failed on {t['asset']}"

    receipt = {
        "version": "V3_Meshy_PBR_Parasol",
        "textures_count": len(tex_receipts),
        "textures": tex_receipts,
        "materials": sorted([m.get_path_name() for m in mats.values()]),
        "meshes": mesh_receipts,
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("PTP_V3_UE5_IMPORT_ALL_OK " + str(RECEIPT), flush=True)


if __name__ == "__main__":
    main()
