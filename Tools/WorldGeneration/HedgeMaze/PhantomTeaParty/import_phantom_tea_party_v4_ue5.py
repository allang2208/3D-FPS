"""UE 5.8 Headless (-NullRHI) Importer (V4 Museum-Grade Photoreal PBR & Sculptural Overhaul)
for HedgeMaze Exclusive Event #19 「午夜无人茶会 (`phantomTeaParty`)」.

Updates in-place under `/Game/Dungeons/HedgeMaze/PhantomTeaParty/` (keeping exact locked asset paths,
collision KBoxElems & Meshy doll assets intact -> ZERO C++ recompile needed!):
  - Imports 6 V4 calibrated 2K PBR texture sets (18 textures, NeverStream=False, VT=False):
      * T_HM_PTP_ParasolCanopy   (RGBA w/ crisp Belgian Chantilly scalloped picot mask!)
      * T_HM_PTP_Tablecloth      (RGBA w/ polar Belgian Chantilly scalloped picot mask!)
      * T_HM_PTP_CarvedWood      (Seamless French-polished figured antique walnut)
      * T_HM_PTP_TuftedVelvet    (Deep aristocratic wine-oxblood crushed velvet + gold bullion runner)
      * T_HM_PTP_TeaServiceAtlas (Repoussé silver, gilt brass, Royal bone-china, beeswax, baked patisserie, 00:00 dial)
      * T_HM_PTP_RoseBotanical   (NEW 2K photoreal heirloom dusty-blush rose petals & dark emerald veined leaves!)
  - Upgrades SM6 Materials:
      * M_HM_PTP_ParasolCanopy & M_HM_PTP_Tablecloth -> BLEND_MASKED (Nanite-enabled!) crisp scalloped Chantilly lace hem!
      * M_HM_PTP_TeaServiceAtlas -> High-gloss bone-china (spec 0.72) + subtle night-courtyard grazing metallic rim!
      * M_HM_PTP_CrimsonTea -> Deep mirror-gloss blood-ruby tea (eliminating flat pink cartoon glow!)
      * M_HM_PTP_RoseBotanical -> Photoreal 2K textured botanical rose petals & veined leaves (zero white paper emissive!)
      * M_HM_PTP_TeaSteam -> Delicate slender translucent vapor (Op <= 0.15, zero pastry obstruction!)
  - Re-imports the 5 V4 overhauled meshes (keeping the 4 approved V3.3 Meshy doll meshes 100% untouched!):
      * SM_HM_PTP_GazeboPavilion        (Nanite=True, 4 KBoxElem)
      * SM_HM_PTP_BanquetTableAndChairs (Nanite=True, 5 KBoxElem)
      * SM_HM_PTP_TeaServiceIntact      (Non-Nanite, 3 offline Blender LODs via import_lod)
      * SM_HM_PTP_CandleFlames          (Non-Nanite)
      * SM_HM_PTP_TeaSteam              (Non-Nanite)
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

V4_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PhantomTeaParty/V4")
TEX_DIR  = V4_ROOT / "Textures"
FBX_DIR  = V4_ROOT / "FBX"
PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261226-PhantomTeaParty-V4")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT  = PROD_DIR / "phantom_tea_party_v4_ue5_receipt.json"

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
            tex.set_editor_property("flip_green_channel", False)
        except Exception:
            pass
    elif kind == "ORM":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD)
    elif kind == "HMASK":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD)
        try:
            tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
        except Exception:
            pass

    if kind in ("BC", "N"):
        try:
            tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
        except Exception:
            pass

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
    print(f"[PTP_V4_TEX] {asset_name} ({kind}) saved", flush=True)
    return tex, info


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
    if blend_mode == u.BlendMode.BLEND_MASKED:
        try:
            mat.set_editor_property("opacity_mask_clip_value", 0.45)
        except Exception:
            pass
    try:
        mat.set_editor_property("used_with_static_lighting", True)
    except Exception:
        pass
    return mat


def save_mat(mat: u.Material, label: str) -> u.Material:
    mat_lib.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {mat.get_path_name()}")
    print(f"[PTP_V4_MAT] {mat.get_path_name()} saved ({label})", flush=True)
    return mat


def build_pbr_tex_material(
    mat_name: str,
    tex_bc: u.Texture2D,
    tex_n: u.Texture2D,
    tex_orm: u.Texture2D,
    nanite: bool = True,
    use_vc_ao: bool = True,
    velvet_fresnel: float = 0.0,
    spec_default: float = 0.50,
    masked_alpha: bool = False,
    metal_rim_sheen: float = 0.0,
) -> u.Material:
    blend = u.BlendMode.BLEND_MASKED if masked_alpha else u.BlendMode.BLEND_OPAQUE
    mat = make_mat(mat_name, blend, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, nanite)

    s_bc = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -660, -240)
    s_bc.set_editor_property("texture", tex_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    s_n = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -660, 0)
    s_n.set_editor_property("texture", tex_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    s_orm = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -660, 240)
    s_orm.set_editor_property("texture", tex_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    bc_out_node, bc_out_pin = s_bc, "RGB"
    if velvet_fresnel > 0.001:
        n_fr = mat_lib.create_material_expression(mat, u.MaterialExpressionFresnel, -660, -440)
        n_fr.set_editor_property("exponent", 3.1)
        n_fr.set_editor_property("base_reflect_fraction", 0.02)
        n_sc = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -480, -440)
        n_sc.set_editor_property("r", velvet_fresnel)
        n_mul = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -340, -400)
        assert mat_lib.connect_material_expressions(n_fr, "", n_mul, "A")
        assert mat_lib.connect_material_expressions(n_sc, "", n_mul, "B")
        n_one = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -340, -310)
        n_one.set_editor_property("r", 1.0)
        n_add = mat_lib.create_material_expression(mat, u.MaterialExpressionAdd, -210, -360)
        assert mat_lib.connect_material_expressions(n_one, "", n_add, "A")
        assert mat_lib.connect_material_expressions(n_mul, "", n_add, "B")
        n_bc_m = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -80, -260)
        assert mat_lib.connect_material_expressions(s_bc, "RGB", n_bc_m, "A")
        assert mat_lib.connect_material_expressions(n_add, "", n_bc_m, "B")
        bc_out_node, bc_out_pin = n_bc_m, ""

    # Optional ultra-subtle grazing moonlight-rim catch on exposed metallic contours ONLY
    # (strictly masked by BVH AO & ORM AO so shadowed undersides & crevices stay rich dark shadow — ZERO milky gray!)
    if metal_rim_sheen > 0.001:
        n_mfr = mat_lib.create_material_expression(mat, u.MaterialExpressionFresnel, -780, -480)
        n_mfr.set_editor_property("exponent", 3.4)
        n_mfr.set_editor_property("base_reflect_fraction", 0.02)
        n_vc_r = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -780, -370)
        n_ma = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -600, -450)
        assert mat_lib.connect_material_expressions(n_mfr, "", n_ma, "A")
        assert mat_lib.connect_material_expressions(n_vc_r, "B", n_ma, "B")  # Zero on shadowed undersides/crevices!
        n_mb = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -470, -450)
        assert mat_lib.connect_material_expressions(n_ma, "", n_mb, "A")
        assert mat_lib.connect_material_expressions(s_orm, "R", n_mb, "B")  # Zero inside engraved tarnish recesses!
        n_m1 = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -350, -450)
        assert mat_lib.connect_material_expressions(n_mb, "", n_m1, "A")
        assert mat_lib.connect_material_expressions(s_orm, "B", n_m1, "B")  # Metallic mask ONLY!
        n_ms = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -350, -340)
        n_ms.set_editor_property("r", metal_rim_sheen)
        n_m2 = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -220, -420)
        assert mat_lib.connect_material_expressions(n_m1, "", n_m2, "A")
        assert mat_lib.connect_material_expressions(n_ms, "", n_m2, "B")
        n_m3 = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -90, -420)
        assert mat_lib.connect_material_expressions(s_bc, "RGB", n_m3, "A")
        assert mat_lib.connect_material_expressions(n_m2, "", n_m3, "B")
        assert mat_lib.connect_material_property(n_m3, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ao_node, ao_pin = s_orm, "R"
    if use_vc_ao:
        n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -660, 460)
        n_lo = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -480, 440)
        n_lo.set_editor_property("r", 0.50)
        n_hi = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -480, 510)
        n_hi.set_editor_property("r", 1.0)
        n_lrp = mat_lib.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -320, 460)
        assert mat_lib.connect_material_expressions(n_lo, "", n_lrp, "A")
        assert mat_lib.connect_material_expressions(n_hi, "", n_lrp, "B")
        assert mat_lib.connect_material_expressions(n_vc, "B", n_lrp, "Alpha")
        n_ao_m = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -150, 340)
        assert mat_lib.connect_material_expressions(s_orm, "R", n_ao_m, "A")
        assert mat_lib.connect_material_expressions(n_lrp, "", n_ao_m, "B")
        ao_node, ao_pin = n_ao_m, ""

    n_spec = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -180, 120)
    n_spec.set_editor_property("r", spec_default)

    assert mat_lib.connect_material_property(bc_out_node, bc_out_pin, u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
    assert mat_lib.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(n_spec, "", u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(ao_node, ao_pin, u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    if masked_alpha:
        assert mat_lib.connect_material_property(s_bc, "A", u.MaterialProperty.MP_OPACITY_MASK)
    return save_mat(mat, f"V4 PBR ({tex_bc.get_name()}, masked={masked_alpha})")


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


CWR_CUP_MAT = "/Game/Fluids/ClearwaterV2Rain/M_CWR_Cup"
CW2_CUP_MAT = "/Game/Fluids/ClearwaterV2/M_CW2_Cup"


def build_clearwater_crimson_tea_mi():
    """Clone our approved ClearwaterV2Rain SingleLayerWater parent (/Game/Fluids/ClearwaterV2Rain/M_CWR_Cup)
    into a dedicated local parent M_HM_PTP_CrimsonTeaWater (never modifying shared M_CWR_Cup!), zeroing out
    only T3-specific fountain Foam & HM41_Reeds torch blotch, then derive MI_HM_PTP_CrimsonTeaWater with
    physically calibrated Beer-Lambert optical absorption/scattering for translucent Victorian Ruby-Amber Black Tea!"""
    src_path = CWR_CUP_MAT if lib.does_asset_exist(CWR_CUP_MAT) else CW2_CUP_MAT
    if not lib.does_asset_exist(src_path):
        raise RuntimeError(f"Missing approved ClearwaterV2/Rain parent material: {src_path}")

    parent_pkg = f"{DST_MAT}/M_HM_PTP_CrimsonTeaWater"
    if lib.does_asset_exist(parent_pkg):
        lib.delete_asset(parent_pkg)
    parent = lib.duplicate_asset(src_path, parent_pkg)
    if not parent:
        raise RuntimeError(f"Failed duplicating {src_path} -> {parent_pkg}")
    parent.modify()

    foam_patched, reeds_patched = False, False
    for expr in mat_lib.get_material_expressions(parent):
        desc = ""
        try:
            desc = str(expr.get_editor_property("desc"))
        except Exception:
            continue
        if desc in ("NativeWater20260926.Foam", "Foam"):
            expr.modify()
            expr.set_editor_property("code", "return 0.0;")
            foam_patched = True
        elif desc in ("NativeWater20260926.HM41_Reeds", "HM41_Reeds"):
            expr.modify()
            expr.set_editor_property("code", "return float3(0.0, 0.0, 0.0);")
            reeds_patched = True

    errs = mat_lib.recompile_material(parent)
    if errs:
        raise RuntimeError(f"Failed compiling {parent_pkg}: {errs}")
    lib.save_loaded_asset(parent, False)
    print(f"[PTP_V4_WATER] Parent {parent_pkg} cloned from {src_path} (foam={foam_patched}, reeds={reeds_patched})", flush=True)

    s_names = [str(n) for n in mat_lib.get_scalar_parameter_names(parent)]
    v_names = [str(n) for n in mat_lib.get_vector_parameter_names(parent)]

    mi_name = "MI_HM_PTP_CrimsonTeaWater"
    mi_pkg = f"{DST_MAT}/{mi_name}"
    if lib.does_asset_exist(mi_pkg):
        lib.delete_asset(mi_pkg)
    mi = tools.create_asset(mi_name, DST_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if not mi:
        raise RuntimeError(f"Failed creating {mi_pkg}")
    mat_lib.set_material_instance_parent(mi, parent)

    # Beer-Lambert optical tuning for 4.9 cm deep ivory bone-china teacups (glowing translucent amber-crimson rim -> deep burgundy-ruby center!)
    scalar_overrides = {
        "NativeWaveScale":       0.006,  # Delicate <0.4 mm micro-tremor so liquid never clips thin porcelain wall!
        "NativeCausticStrength": 0.32,   # Warm steeped-tea caustic shimmer on white bone-china interior floor!
        "NormalSlope":           0.42,   # Silky mirror tea ripples catching candlelight!
        "CWSmooth":              0.022,
        "CWUpper":               1.0,
        "CWActive":              1.0,
        "CWOpenSky":             0.0,    # Protected under Grand Parasol (zero rain splash ripples!)
        "CWSpacing":             12.0,
    }
    vector_overrides = {
        "WaterColorShallow":     u.LinearColor(0.44, 0.070, 0.014, 1.0),
        "WaterColorDeep":        u.LinearColor(0.088, 0.006, 0.002, 1.0),
        "NativeAbsorptionPerCm": u.LinearColor(0.28, 1.75, 3.05, 0.0),
        "NativeScatteringPerCm": u.LinearColor(0.036, 0.0042, 0.0008, 0.0),
        "SpringOrigin":          u.LinearColor(0.0, 0.0, -99999.0, 0.0),
    }

    applied_s, applied_v = {}, {}
    for k, val in scalar_overrides.items():
        if k in s_names:
            mat_lib.set_material_instance_scalar_parameter_value(mi, k, float(val))
            applied_s[k] = val
    for k, col in vector_overrides.items():
        if k in v_names:
            mat_lib.set_material_instance_vector_parameter_value(mi, k, col)
            applied_v[k] = [round(col.r, 5), round(col.g, 5), round(col.b, 5), round(col.a, 5)]

    mat_lib.update_material_instance(mi)
    mi.modify()
    lib.save_loaded_asset(mi, False)
    print(f"[PTP_V4_WATER] {mi_pkg} saved (SingleLayerWater Black Tea) scalars={applied_s} vectors={applied_v}", flush=True)
    return mi, {"asset": mi_pkg, "parent": parent_pkg, "source_template": src_path, "scalars": applied_s, "vectors": applied_v}


def build_v4_specialized_materials() -> dict[str, u.Material]:
    out = {}

    # 1) Approved ClearwaterV2Rain SingleLayerWater Ruby-Amber Black Tea (`MI_HM_PTP_CrimsonTeaWater`)!
    mi_tea, _ = build_clearwater_crimson_tea_mi()
    out["CrimsonTea"] = mi_tea

    # 2) Delicate Wispy Translucent Tea Steam (Softened Opacity <= 0.15 so pastries stay crystal clear!)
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
float vFade = smoothstep(0.0, 0.25, UV.y) * (1.0 - smoothstep(0.48, 1.0, UV.y));
float w1 = 0.5 + 0.5 * sin((UV.y * 6.5 - T * 1.15) + sin(UV.x * 4.2 + ph) * 1.6);
float w2 = 0.5 + 0.5 * cos((UV.y * 9.0 - T * 1.55) - UV.x * 3.8 + ph * 1.7);
float wisp = pow(saturate(w1 * 0.6 + w2 * 0.4), 1.45);
float op = saturate(uEdge * uEdge * vFade * wisp * 0.16);
float3 col = lerp(float3(0.86, 0.44, 0.46), float3(0.76, 0.72, 0.74), saturate(UV.y * 1.35)) * 0.45;
OutOpacity = op;
return col;
'''
    c = mk_custom(m_stm, "HM_PTP_TeaSteam_V4", code, ["UV", "T", "VC"], [("OutOpacity", u.CustomMaterialOutputType.CMOT_FLOAT1)])
    assert mat_lib.connect_material_expressions(n_uv, "", c, "UV")
    assert mat_lib.connect_material_expressions(n_t, "", c, "T")
    assert mat_lib.connect_material_expressions(n_vc, "", c, "VC")
    assert mat_lib.connect_material_property(c, "return", u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert mat_lib.connect_material_property(c, "OutOpacity", u.MaterialProperty.MP_OPACITY)
    out["TeaSteam"] = save_mat(m_stm, "Delicate Ethereal Rising Tea Steam")

    return out


def make_kbox(cx, cy, cz, sx, sy, sz, yaw_deg=0.0):
    box = u.KBoxElem()
    box.set_editor_property("center", u.Vector(float(cx), float(cy), float(cz)))
    box.set_editor_property("rotation", u.Rotator(0.0, float(yaw_deg), 0.0))
    box.set_editor_property("x", float(sx))
    box.set_editor_property("y", float(sy))
    box.set_editor_property("z", float(sz))
    return box


def import_mesh(fbx_path: Path, asset_name: str, slot_map: dict, nanite: bool, kboxes=None, lod_fbxs=None) -> dict:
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
    # Import updated offline LODs FIRST so legacy unused material slots from prior LOD1/LOD2 can be purged cleanly!
    if lod_fbxs and not nanite:
        for li, lpath in enumerate(lod_fbxs, start=1):
            if not lpath.exists():
                raise FileNotFoundError(lpath)
            ok = mesh_sub.import_lod(sm, li, str(lpath))
            if ok < 0:
                raise RuntimeError(f"import_lod failed for {asset_name} LOD{li}")
        try:
            sm.set_editor_property("auto_compute_lod_screen_size", False)
            mesh_sub.set_lod_screen_sizes(sm, [1.0, 0.28, 0.11])
        except Exception:
            pass
    if hasattr(mesh_sub, "remove_unused_material_slots"):
        try:
            mesh_sub.remove_unused_material_slots(sm)
        except Exception:
            pass
    # Identify slots ACTUALLY referenced by any LOD section so unused V1/V3 residual slots never block reimport!
    used_slots = set()
    try:
        n_lods_cur = sm.get_num_lods()
        for li in range(n_lods_cur):
            n_sec = sm.get_num_sections(li)
            for si in range(n_sec):
                try:
                    used_slots.add(int(mesh_sub.get_lod_material_slot(sm, li, si)))
                except Exception:
                    pass
    except Exception:
        used_slots = None

    fallback_mat = next(iter(slot_map.values()))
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
            if used_slots is not None and i not in used_slots:
                m_obj = fallback_mat
                print(f"[PTP_V4_MESH] Unused legacy slot[{i}] imp='{imp_name}' on {asset_name} -> fallback {m_obj.get_name()}", flush=True)
            else:
                raise RuntimeError(f"Unbound ACTIVE slot[{i}] imp='{imp_name}' name='{sname}' on {asset_name}")
        sm.set_material(i, m_obj)
        bound.append(f"{imp_name or sname}={m_obj.get_name()}")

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
    print(f"[PTP_V4_MESH] {asset_name}: nanite={info['nanite']} lods={lod_tris} boxes={n_boxes} slots={bound}", flush=True)
    return info


def build_patisserie_relief_material(t_bc, t_n, t_orm, t_hmask) -> u.Material:
    """SM6 Heightmap-Driven Luxury Patisserie Relief Material (matches FPSGAME Food Workflow M_CookingDishRelief_PBR!):
    BumpOffset height parallax from HMask.R + ClearCoat/WetGlaze specular from HMask.G + Gold-Leaf Metallic from ORM.B!"""
    mat = make_mat("M_HM_PTP_PatisserieRelief", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, False)

    uv0 = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1180, -120)
    t_h0 = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -960, -280)
    t_h0.set_editor_property("texture", t_hmask)
    t_h0.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    assert mat_lib.connect_material_expressions(uv0, "", t_h0, "UVs")

    p_hr = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -960, -60)
    p_hr.set_editor_property("r", 0.015)

    bump = mat_lib.create_material_expression(mat, u.MaterialExpressionBumpOffset, -700, -140)
    bump.set_editor_property("reference_plane", 0.5)
    assert mat_lib.connect_material_expressions(uv0, "", bump, "Coordinate")
    assert mat_lib.connect_material_expressions(t_h0, "R", bump, "Height")
    assert mat_lib.connect_material_expressions(p_hr, "", bump, "HeightRatioInput")

    s_bc = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -440, -340)
    s_bc.set_editor_property("texture", t_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    assert mat_lib.connect_material_expressions(bump, "", s_bc, "UVs")

    s_orm = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -440, -60)
    s_orm.set_editor_property("texture", t_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    assert mat_lib.connect_material_expressions(bump, "", s_orm, "UVs")

    s_n = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -440, 220)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    assert mat_lib.connect_material_expressions(bump, "", s_n, "UVs")

    s_h1 = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -440, 480)
    s_h1.set_editor_property("texture", t_hmask)
    s_h1.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    assert mat_lib.connect_material_expressions(bump, "", s_h1, "UVs")

    # Cavity AO deepening on BaseColor for lush berry & pastry depth
    ao_l = mat_lib.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -180, -240)
    ao_l.set_editor_property("const_a", 0.72)
    ao_l.set_editor_property("const_b", 1.0)
    assert mat_lib.connect_material_expressions(s_orm, "R", ao_l, "Alpha")
    bc_m = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -40, -300)
    assert mat_lib.connect_material_expressions(s_bc, "RGB", bc_m, "A")
    assert mat_lib.connect_material_expressions(ao_l, "", bc_m, "B")
    assert mat_lib.connect_material_property(bc_m, "", u.MaterialProperty.MP_BASE_COLOR)

    # Metallic (0 on pastries, 0.94 on edible 24k gold-leaf flake!)
    assert mat_lib.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)

    # Dynamic Wet Berry & Chocolate Ganache Specular Boost: lerp(0.36, 0.96, WetMask)
    sp_l = mat_lib.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -160, 40)
    sp_l.set_editor_property("const_a", 0.36)
    sp_l.set_editor_property("const_b", 0.96)
    assert mat_lib.connect_material_expressions(s_h1, "G", sp_l, "Alpha")
    assert mat_lib.connect_material_property(sp_l, "", u.MaterialProperty.MP_SPECULAR)

    mp_cc0 = getattr(u.MaterialProperty, "MP_CLEAR_COAT", None)
    mp_cc1 = getattr(u.MaterialProperty, "MP_CLEAR_COAT_ROUGHNESS", None)
    if mp_cc0 is not None and mp_cc1 is not None:
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
        assert mat_lib.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
        c_cc = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -220, 440)
        c_cc.set_editor_property("r", 0.76)
        cc_m = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -60, 440)
        assert mat_lib.connect_material_expressions(s_h1, "G", cc_m, "A")
        assert mat_lib.connect_material_expressions(c_cc, "", cc_m, "B")
        assert mat_lib.connect_material_property(cc_m, "", mp_cc0)
        c_ccr = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -60, 540)
        c_ccr.set_editor_property("r", 0.11)
        assert mat_lib.connect_material_property(c_ccr, "", mp_cc1)
    else:
        # UE 5.8 Substrate-clean DefaultLit WetGlaze path
        c_gs = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -260, 320)
        c_gs.set_editor_property("r", 0.72)
        ga = mat_lib.create_material_expression(mat, u.MaterialExpressionMultiply, -140, 300)
        assert mat_lib.connect_material_expressions(s_h1, "G", ga, "A")
        assert mat_lib.connect_material_expressions(c_gs, "", ga, "B")
        c_gr = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -140, 400)
        c_gr.set_editor_property("r", 0.10)
        rl = mat_lib.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -20, 220)
        assert mat_lib.connect_material_expressions(s_orm, "G", rl, "A")
        assert mat_lib.connect_material_expressions(c_gr, "", rl, "B")
        assert mat_lib.connect_material_expressions(ga, "", rl, "Alpha")
        assert mat_lib.connect_material_property(rl, "", u.MaterialProperty.MP_ROUGHNESS)

    assert mat_lib.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    assert mat_lib.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)
    return save_mat(mat, "V4.1 Heightmap Food Relief (BumpOffset + WetGlaze)")


def build_cake_stand_pewter_material(tex_bc, tex_n, tex_orm) -> u.Material:
    """V4.2 Museum Matte Aged-Pewter & Dark-Side-Engineered SM6 Material (`M_HM_PTP_CakeStand`):
      - True 28-ray BVH contact AO darkens BaseColor (lerp 0.38..1.00) & raises Roughness (+0.16)
        in pastry contact zones, under-tier shadows, gadroon valleys & gallery sockets!
      - Matte-satin aged pewter Metallic (0.38..0.76) & Roughness (0.42..0.82) eliminate plastic shine
        and let candlelight create rich warm-to-cool shadow gradation!
      - Shadow-side silhouette rim separation ONLY on exposed upward-biased grazing edges (pow(Fresnel,3.8)
        * smoothstep(0.45,0.95,VC.B) * ORM.R * upHemisphere) — ZERO milky glow on shadowed undersides!
    """
    mat = make_mat("M_HM_PTP_CakeStand", u.BlendMode.BLEND_OPAQUE, u.MaterialShadingModel.MSM_DEFAULT_LIT, False, False)

    s_bc = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, -240)
    s_bc.set_editor_property("texture", tex_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    s_n = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 0)
    s_n.set_editor_property("texture", tex_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    s_orm = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 240)
    s_orm.set_editor_property("texture", tex_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -760, 480)
    n_fr = mat_lib.create_material_expression(mat, u.MaterialExpressionFresnel, -760, -440)
    n_fr.set_editor_property("exponent", 3.8)
    n_fr.set_editor_property("base_reflect_fraction", 0.01)

    code = r'''
float bvhAO = saturate(VC.b);
float cavDark = lerp(0.38, 1.00, pow(bvhAO, 1.15));
float3 outBC = BC * cavDark;

// Deep crevices & undersides become slightly more matte & oxidized (less metallic) for velvety dark-side weight!
OutRough = clamp(ORM.g + (1.0 - bvhAO) * 0.16, 0.36, 0.88);
OutMetal = clamp(ORM.b * lerp(0.74, 1.00, bvhAO), 0.28, 0.86);
OutAO    = saturate(ORM.r * lerp(0.30, 1.00, bvhAO));
OutSpec  = 0.42;

// Whisper-soft cool-moonlight grazing rim ONLY on exposed silhouettes (ZERO flat glow on undersides/cavities!)
float upBias = saturate(WNormal.z * 0.45 + 0.55);
float rimMask = saturate(RimFr) * smoothstep(0.45, 0.94, bvhAO) * saturate(ORM.r) * upBias;
OutEmissive = outBC * float3(0.76, 0.81, 0.90) * (rimMask * 0.026);
return outBC;
'''
    n_wn = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -760, -560)
    c = mk_custom(mat, "HM_PTP_CakeStand_MatteDarkSide_V42", code, ["BC", "ORM", "VC", "RimFr", "WNormal"], [
        ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutMetal",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",       u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",     u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutEmissive", u.CustomMaterialOutputType.CMOT_FLOAT3),
    ], x=-320, y=-40)
    assert mat_lib.connect_material_expressions(s_bc, "RGB", c, "BC")
    assert mat_lib.connect_material_expressions(s_orm, "RGB", c, "ORM")
    assert mat_lib.connect_material_expressions(n_vc, "", c, "VC")
    assert mat_lib.connect_material_expressions(n_fr, "", c, "RimFr")
    assert mat_lib.connect_material_expressions(n_wn, "", c, "WNormal")

    assert mat_lib.connect_material_property(c, "return", u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(c, "OutMetal", u.MaterialProperty.MP_METALLIC)
    assert mat_lib.connect_material_property(c, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(c, "OutSpec", u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(c, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    assert mat_lib.connect_material_property(c, "OutEmissive", u.MaterialProperty.MP_EMISSIVE_COLOR)
    return save_mat(mat, "V4.2 Matte Aged Pewter Cake Stand (BVH Cavity + Dark-Side Moonlight Rim)")


def main():
    import sys
    meshes_only = "--meshes-only" in sys.argv
    tea_only = "--tea-service-only" in sys.argv
    water_only = "--tea-water-only" in sys.argv
    tex_receipts = []
    if water_only:
        # Ultra-fast V4.3 update: build ClearwaterV2Rain SingleLayerWater Ruby-Amber Black Tea MI & bind onto CrimsonTea slot!
        mi_tea, w_meta = build_clearwater_crimson_tea_mi()
        sm = must_load(f"{DST_MESH}/SM_HM_PTP_TeaServiceIntact")
        sm.modify()
        swapped = 0
        for i, smat in enumerate(sm.get_editor_property("static_materials")):
            imp_name = str(smat.get_editor_property("imported_material_slot_name"))
            sname = str(smat.get_editor_property("material_slot_name"))
            if "crimsontea" in imp_name.lower() or "crimsontea" in sname.lower():
                sm.set_material(i, mi_tea)
                swapped += 1
        assert swapped >= 1, "CrimsonTea slot not found on SM_HM_PTP_TeaServiceIntact!"
        lib.save_loaded_asset(sm, False)
        r_w = PROD_DIR / "phantom_tea_party_v4_3_water_receipt.json"
        r_w.write_text(json.dumps({"version": "V4.3_ClearwaterV2Rain_CrimsonTea", "water_mi": w_meta, "swapped_slots": swapped}, indent=2, ensure_ascii=False), encoding="utf-8")
        print("PTP_V4_3_WATER_SWAP_OK", swapped, str(r_w), flush=True)
        return
    if tea_only:
        # Fast V4.3 incremental update: TeaServiceAtlas + Patisserie + CakeStandPewter + ClearwaterV2Rain CrimsonTea + SM_HM_PTP_TeaServiceIntact!
        t_tsa_bc, r1 = import_texture(TEX_DIR / "T_HM_PTP_TeaServiceAtlas_BC.png",  "T_HM_PTP_TeaServiceAtlas_BC",  "BC")
        t_tsa_n,  r2 = import_texture(TEX_DIR / "T_HM_PTP_TeaServiceAtlas_N.png",   "T_HM_PTP_TeaServiceAtlas_N",   "N")
        t_tsa_o,  r3 = import_texture(TEX_DIR / "T_HM_PTP_TeaServiceAtlas_ORM.png", "T_HM_PTP_TeaServiceAtlas_ORM", "ORM")
        t_pat_bc, r4 = import_texture(TEX_DIR / "T_HM_PTP_Patisserie_BC.png",       "T_HM_PTP_Patisserie_BC",       "BC")
        t_pat_n,  r5 = import_texture(TEX_DIR / "T_HM_PTP_Patisserie_N.png",        "T_HM_PTP_Patisserie_N",        "N")
        t_pat_o,  r6 = import_texture(TEX_DIR / "T_HM_PTP_Patisserie_ORM.png",      "T_HM_PTP_Patisserie_ORM",      "ORM")
        t_pat_hm, r7 = import_texture(TEX_DIR / "T_HM_PTP_Patisserie_HMask.png",    "T_HM_PTP_Patisserie_HMask",    "HMASK")
        t_cs_bc,  r8 = import_texture(TEX_DIR / "T_HM_PTP_CakeStand_BC.png",        "T_HM_PTP_CakeStand_BC",        "BC")
        t_cs_n,   r9 = import_texture(TEX_DIR / "T_HM_PTP_CakeStand_N.png",         "T_HM_PTP_CakeStand_N",         "N")
        t_cs_o,  r10 = import_texture(TEX_DIR / "T_HM_PTP_CakeStand_ORM.png",       "T_HM_PTP_CakeStand_ORM",       "ORM")
        tex_receipts.extend([r1, r2, r3, r4, r5, r6, r7, r8, r9, r10])
        m_tsa   = build_pbr_tex_material("M_HM_PTP_TeaServiceAtlas", t_tsa_bc, t_tsa_n, t_tsa_o, nanite=True, use_vc_ao=True, velvet_fresnel=0.00, spec_default=0.70, metal_rim_sheen=0.042)
        m_pat   = build_patisserie_relief_material(t_pat_bc, t_pat_n, t_pat_o, t_pat_hm)
        m_stand = build_cake_stand_pewter_material(t_cs_bc, t_cs_n, t_cs_o)
        mi_tea, _ = build_clearwater_crimson_tea_mi()
        mats = {
            "TeaServiceAtlas":  m_tsa,
            "CrimsonTea":       mi_tea,
            "PatisserieRelief": m_pat,
            "CakeStandPewter":  m_stand,
            "RoseBotanical":    must_load(f"{DST_MAT}/M_HM_PTP_RoseBotanical"),
            "CandleWick":       must_load("/Game/Dungeons/HedgeMaze/LanternHuskWorkbench/Materials/MI_HM_LHW_CandleWick"),
            "ForgedGothicIron": must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_ForgedGothicIron"),
            "TuftedVelvet":     must_load(f"{DST_MAT}/M_HM_PTP_TuftedVelvet"),
            "AntiqueBrass":     m_tsa,
            "GoldTrim":         m_tsa,
            "CrackedPorcelain": m_tsa,
            "BeeswaxCandle":    m_tsa,
            "AgedSilver":       m_tsa,
            "OxbloodVelvet":    must_load(f"{DST_MAT}/M_HM_PTP_TuftedVelvet"),
            "PaleRose":         must_load(f"{DST_MAT}/M_HM_PTP_RoseBotanical"),
            "RoseFoliage":      must_load(f"{DST_MAT}/M_HM_PTP_RoseBotanical"),
        }
        m_tea = import_mesh(
            FBX_DIR / "SM_HM_PTP_TeaServiceIntact.fbx", "SM_HM_PTP_TeaServiceIntact", mats, nanite=False, kboxes=None,
            lod_fbxs=[FBX_DIR / "SM_HM_PTP_TeaServiceIntact_LOD1.fbx", FBX_DIR / "SM_HM_PTP_TeaServiceIntact_LOD2.fbx"],
        )
        assert m_tea["lod_count"] == 3
        for t in tex_receipts:
            assert not t["never_stream"] and not t["vt"]
        r_v41 = PROD_DIR / "phantom_tea_party_v4_1_tea_receipt.json"
        r_v41.write_text(json.dumps({"version": "V4.2_ZeroStretch_HeightmapPatisserie_MattePewterStand", "textures": tex_receipts, "mesh": m_tea}, indent=2, ensure_ascii=False), encoding="utf-8")
        print("PTP_V4_2_TEA_UE5_IMPORT_OK", m_tea["lod_tris"], str(r_v41), flush=True)
        return
    if meshes_only:
        mats = {
            "ParasolCanopy":    must_load(f"{DST_MAT}/M_HM_PTP_ParasolCanopy"),
            "Tablecloth":       must_load(f"{DST_MAT}/M_HM_PTP_Tablecloth"),
            "CarvedWood":       must_load(f"{DST_MAT}/M_HM_PTP_CarvedWood"),
            "TuftedVelvet":     must_load(f"{DST_MAT}/M_HM_PTP_TuftedVelvet"),
            "TeaServiceAtlas":  must_load(f"{DST_MAT}/M_HM_PTP_TeaServiceAtlas"),
            "RoseBotanical":    must_load(f"{DST_MAT}/M_HM_PTP_RoseBotanical"),
            "PatisserieRelief": must_load(f"{DST_MAT}/M_HM_PTP_PatisserieRelief"),
            "CakeStandPewter":  must_load(f"{DST_MAT}/M_HM_PTP_CakeStand"),
            "CrimsonTea":       must_load(f"{DST_MAT}/MI_HM_PTP_CrimsonTeaWater"),
            "TeaSteam":         must_load(f"{DST_MAT}/M_HM_PTP_TeaSteam"),
        }
    else:
        # 1) Import all 6 V4 Photoreal PBR Texture Sets + Patisserie Heightmap Set!
        tex_sets = {}
        for base in ("ParasolCanopy", "Tablecloth", "CarvedWood", "TuftedVelvet", "TeaServiceAtlas", "RoseBotanical"):
            t_bc, r_bc   = import_texture(TEX_DIR / f"T_HM_PTP_{base}_BC.png",  f"T_HM_PTP_{base}_BC",  "BC")
            t_n,  r_n    = import_texture(TEX_DIR / f"T_HM_PTP_{base}_N.png",   f"T_HM_PTP_{base}_N",   "N")
            t_orm, r_orm = import_texture(TEX_DIR / f"T_HM_PTP_{base}_ORM.png", f"T_HM_PTP_{base}_ORM", "ORM")
            tex_sets[base] = (t_bc, t_n, t_orm)
            tex_receipts.extend([r_bc, r_n, r_orm])
        t_pat_bc, r_p1 = import_texture(TEX_DIR / "T_HM_PTP_Patisserie_BC.png",    "T_HM_PTP_Patisserie_BC",    "BC")
        t_pat_n,  r_p2 = import_texture(TEX_DIR / "T_HM_PTP_Patisserie_N.png",     "T_HM_PTP_Patisserie_N",     "N")
        t_pat_o,  r_p3 = import_texture(TEX_DIR / "T_HM_PTP_Patisserie_ORM.png",   "T_HM_PTP_Patisserie_ORM",   "ORM")
        t_pat_hm, r_p4 = import_texture(TEX_DIR / "T_HM_PTP_Patisserie_HMask.png", "T_HM_PTP_Patisserie_HMask", "HMASK")
        t_cs_bc,  r_c1 = import_texture(TEX_DIR / "T_HM_PTP_CakeStand_BC.png",     "T_HM_PTP_CakeStand_BC",     "BC")
        t_cs_n,   r_c2 = import_texture(TEX_DIR / "T_HM_PTP_CakeStand_N.png",      "T_HM_PTP_CakeStand_N",      "N")
        t_cs_o,   r_c3 = import_texture(TEX_DIR / "T_HM_PTP_CakeStand_ORM.png",    "T_HM_PTP_CakeStand_ORM",    "ORM")
        tex_receipts.extend([r_p1, r_p2, r_p3, r_p4, r_c1, r_c2, r_c3])

        # 2) Build upgraded V4/V4.2 SM6 PBR Materials
        mats = {
            "ParasolCanopy":    build_pbr_tex_material("M_HM_PTP_ParasolCanopy",   *tex_sets["ParasolCanopy"],   nanite=True, use_vc_ao=True, velvet_fresnel=0.38, spec_default=0.42, masked_alpha=True),
            "Tablecloth":       build_pbr_tex_material("M_HM_PTP_Tablecloth",      *tex_sets["Tablecloth"],      nanite=True, use_vc_ao=True, velvet_fresnel=0.12, spec_default=0.35, masked_alpha=True),
            "CarvedWood":       build_pbr_tex_material("M_HM_PTP_CarvedWood",      *tex_sets["CarvedWood"],      nanite=True, use_vc_ao=True, velvet_fresnel=0.00, spec_default=0.58),
            "TuftedVelvet":     build_pbr_tex_material("M_HM_PTP_TuftedVelvet",    *tex_sets["TuftedVelvet"],    nanite=True, use_vc_ao=True, velvet_fresnel=0.48, spec_default=0.36),
            "TeaServiceAtlas":  build_pbr_tex_material("M_HM_PTP_TeaServiceAtlas", *tex_sets["TeaServiceAtlas"], nanite=True, use_vc_ao=True, velvet_fresnel=0.00, spec_default=0.70, metal_rim_sheen=0.042),
            "RoseBotanical":    build_pbr_tex_material("M_HM_PTP_RoseBotanical",   *tex_sets["RoseBotanical"],   nanite=True, use_vc_ao=True, velvet_fresnel=0.22, spec_default=0.42),
            "PatisserieRelief": build_patisserie_relief_material(t_pat_bc, t_pat_n, t_pat_o, t_pat_hm),
            "CakeStandPewter":  build_cake_stand_pewter_material(t_cs_bc, t_cs_n, t_cs_o),
        }
        mats.update(build_v4_specialized_materials())
    mats["CandleFlame"]      = must_load(f"{DST_MAT}/M_HM_PTP_CandleFlame")
    mats["CryptArchStone"]   = must_load("/Game/Dungeons/HedgeMaze/HiddenPassage/Materials/M_HM_HP_CryptArchStone")
    mats["GateAshlar"]       = must_load("/Game/Dungeons/HedgeMaze/PlanA22/Materials/M_HM_A22_Ashlar")
    mats["ForgedGothicIron"] = must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_ForgedGothicIron")
    mats["VineBark"]         = must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V11_NaturalVineBark")
    mats["CandleWick"]       = must_load("/Game/Dungeons/HedgeMaze/LanternHuskWorkbench/Materials/MI_HM_LHW_CandleWick")
    # Backward-compatible aliases for any residual legacy V2/V3 slot names during in-place StaticMesh reimport
    mats["PaleRose"]         = mats["RoseBotanical"]
    mats["RoseFoliage"]      = mats["RoseBotanical"]
    mats["GoldTrim"]         = mats["TeaServiceAtlas"]
    mats["AntiqueBrass"]     = mats["TeaServiceAtlas"]
    mats["TarnishedSilver"]  = mats["TeaServiceAtlas"]
    mats["CrackedPorcelain"] = mats["TeaServiceAtlas"]
    mats["BenchWax"]         = mats["TeaServiceAtlas"]
    mats["LaceTablecloth"]   = mats["Tablecloth"]
    mats["OxbloodVelvet"]    = mats["TuftedVelvet"]

    # 3) Re-import the 5 V4 Sculpted Meshes (Meshy guest bodies & 3 heads stay untouched!)
    mesh_receipts = []
    pav_boxes = [
        make_kbox(0.0, 0.0, 5.5, 315.0, 315.0, 12.5, yaw_deg=22.5),
        make_kbox(-104.6, 104.6, 130.0, 48.0, 48.0, 240.0, yaw_deg=135),
        make_kbox(104.6, 104.6, 44.0, 38.0, 38.0, 72.0, yaw_deg=45),
        make_kbox(-104.6, -104.6, 44.0, 38.0, 38.0, 72.0, yaw_deg=225),
    ]
    mesh_receipts.append(import_mesh(FBX_DIR / "SM_HM_PTP_GazeboPavilion.fbx", "SM_HM_PTP_GazeboPavilion", mats, nanite=True, kboxes=pav_boxes))

    tbl_boxes = [
        make_kbox(0.0, 0.0, 50.0, 126.0, 126.0, 76.0, yaw_deg=0.0),
        make_kbox(0.0, 105.0, 66.0, 56.0, 58.0, 108.0, yaw_deg=-90.0),
        make_kbox(-106.0, 0.0, 66.0, 58.0, 56.0, 108.0, yaw_deg=0.0),
        make_kbox(0.0, -101.0, 66.0, 56.0, 58.0, 108.0, yaw_deg=90.0),
        make_kbox(115.0, -4.0, 66.0, 56.0, 56.0, 108.0, yaw_deg=194.0),
    ]
    mesh_receipts.append(import_mesh(FBX_DIR / "SM_HM_PTP_BanquetTableAndChairs.fbx", "SM_HM_PTP_BanquetTableAndChairs", mats, nanite=True, kboxes=tbl_boxes))

    mesh_receipts.append(import_mesh(
        FBX_DIR / "SM_HM_PTP_TeaServiceIntact.fbx", "SM_HM_PTP_TeaServiceIntact", mats, nanite=False, kboxes=None,
        lod_fbxs=[FBX_DIR / "SM_HM_PTP_TeaServiceIntact_LOD1.fbx", FBX_DIR / "SM_HM_PTP_TeaServiceIntact_LOD2.fbx"],
    ))
    mesh_receipts.append(import_mesh(FBX_DIR / "SM_HM_PTP_CandleFlames.fbx", "SM_HM_PTP_CandleFlames", mats, nanite=False, kboxes=None))
    mesh_receipts.append(import_mesh(FBX_DIR / "SM_HM_PTP_TeaSteam.fbx", "SM_HM_PTP_TeaSteam", mats, nanite=False, kboxes=None))

    for m in mesh_receipts:
        if "TeaServiceIntact" in m["asset"]:
            assert m["lod_count"] == 3, f"Expected 3 LODs on {m['asset']}, got {m['lod_count']}"
    for t in tex_receipts:
        assert not t["never_stream"] and not t["vt"], f"Streaming gate failed on {t['asset']}"

    receipt = {
        "version": "V4_AAA_CloseUp_Overhaul",
        "textures_count": len(tex_receipts),
        "textures": tex_receipts,
        "materials": sorted(list({m.get_path_name() for m in mats.values()})),
        "meshes": mesh_receipts,
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("PTP_V4_UE5_IMPORT_ALL_OK " + str(RECEIPT), flush=True)


if __name__ == "__main__":
    main()
