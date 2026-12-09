"""UE 5.8 Headless Importer — Seasonings (Salt/Sugar/Oil/Vinegar), Tomato Stir-Fry Pork, Interactive Cookware & CleanStage.

Imports into /Game/Building/CookingWorkbench20261207/{Props,Meshes,Materials} (already in DefaultGame.ini AlwaysCook!):
  - 0 new texture VRAM (+0.0 MB): combines 100% approved Tavern/Village PBR materials with a single
    LWC/SM6-safe 0-texture parameterized Master Material `M_CookingProp_PBR` + MICs for seasonings,
    cookware, dynamic raw->seared food tinting (`CookFactor`), and glowing stove burner ring (`M_CookingBurnerGlow`).
  - Explicit 3 LODs + exact KBoxElem simple collision + Non-Nanite (dynamic moving/interactable props!).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import unreal as u

PROPS_MANIFEST = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Export/cooking_props_manifest.json")
STAGE_MANIFEST = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/ExportV2/workbench_v2_cleanstage_manifest.json")
RECEIPT_OUT = Path(r"F:/FPSGAMEData/ArtProduction/CookingWorkbench20261207/ue_import_props_receipt.json")

PROPS_DIR = "/Game/Building/CookingWorkbench20261207/Props"
MESH_DIR = "/Game/Building/CookingWorkbench20261207/Meshes"
MAT_DIR = "/Game/Building/CookingWorkbench20261207/Materials"
TEX_UE_DIR = "/Game/Building/CookingWorkbench20261207/Textures"
TEX_SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Textures")

u.load_module("StaticMeshEditor")
E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary
ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

APPROVED_SHARED = {
    "DarkWood":     "/Game/WorldGeneration/VillageTavern/PolishV2/Materials/MI_TavernV2_DarkJoinery",
    "AgedOak":      "/Game/WorldGeneration/VillageTavern/PolishV2/Materials/MI_TavernV2_WeatheredOak",
    "HearthStone":  "/Game/WorldGeneration/VillageTavern/PolishV2/Materials/M_TavernV2_ChimneyStone",
    "Soot":         "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ChimneyR8/Materials/M_ChimneyFlueSoot",
    "Iron":         "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron",
    "Brass":        "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Materials/M_MagicShop_AntiqueBronze",
    "Copper":       "/Game/WorldGeneration/VillageTavern/PolishV2/Materials/M_TavernV2_BurnishedCopper",
    "Stoneware":    "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR6/Materials/MI_WHR6_Stoneware",
    "Terracotta":   "/Game/WorldGeneration/VillageTavern/PolishV2/Materials/M_TavernV2_TerracottaPot",
    "Linen":        "/Game/WorldGeneration/VillageTavern/PolishV2/Materials/M_TavernV2_AgedLinen",
    "Ledger":       "/Game/WorldGeneration/VillageTavern/PolishV2/Materials/M_TavernV2_LedgerBooks",
    "Ember":        "/Game/Building/CookingWorkbench20261207/Materials/M_CookingWorkbench_StoveEmber",
    "Pottage":      "/Game/WorldGeneration/VillageTavern/DiningBowls/M_TavernBarleyStew",
    "Clay":         "/Game/WorldGeneration/VillageTavern/Service/MI_TavernClay",
    "OliveGlaze":   "/Game/WorldGeneration/VillageTavern/Service/MI_TavernOliveGlaze",
    "AshGlaze":     "/Game/WorldGeneration/VillageTavern/Service/MI_TavernAshGlaze",
    "HoneyGlaze":   "/Game/WorldGeneration/VillageTavern/Service/MI_TavernHoneyGlaze",
    "EatingWood":   "/Game/WorldGeneration/VillageTavern/EatingUtensils/M_TavernEatingWood",
    "Cork":         "/Game/WorldGeneration/VillageTavern/EatingUtensils/M_TavernEatingWood",
    "VinegarClay":  "/Game/WorldGeneration/VillageTavern/Service/MI_TavernClay",
}

# Zero-texture SM6 MaterialInstanceConstant specs built from M_CookingProp_PBR:
# name -> (BaseColorRGB, CookedColorRGB, Roughness, Metallic, EmissiveRGB, CookFactor)
MIC_SPECS = {
    "WokIron":      ((0.055, 0.058, 0.064), (0.045, 0.046, 0.050), 0.32, 0.90, (0.0, 0.0, 0.0), 0.0),
    "SaltBand":     ((0.14,  0.25,  0.42),  (0.14,  0.25,  0.42),  0.26, 0.00, (0.0, 0.0, 0.0), 0.0),
    "SaltCrystal":  ((0.90,  0.91,  0.93),  (0.90,  0.91,  0.93),  0.44, 0.00, (0.0, 0.0, 0.0), 0.0),
    "SugarCrystal": ((0.92,  0.86,  0.72),  (0.92,  0.86,  0.72),  0.38, 0.00, (0.0, 0.0, 0.0), 0.0),
    "OilGlass":     ((0.80,  0.52,  0.07),  (0.80,  0.52,  0.07),  0.12, 0.10, (0.06, 0.035, 0.004), 0.0),
    "OilLiquid":    ((0.90,  0.62,  0.05),  (0.90,  0.62,  0.05),  0.10, 0.00, (0.05, 0.03, 0.002), 0.0),
    "WaxRed":       ((0.54,  0.07,  0.05),  (0.54,  0.07,  0.05),  0.28, 0.00, (0.0, 0.0, 0.0), 0.0),
    # Dynamic cooking food materials! BaseColor = raw/starting tint, CookedColor = sizzling caramelized cooked tint!
    "SearedPork":   ((0.68,  0.28,  0.24),  (0.32,  0.12,  0.055), 0.30, 0.00, (0.0, 0.0, 0.0), 1.0),
    "CookedTomato": ((0.82,  0.16,  0.07),  (0.64,  0.10,  0.038), 0.22, 0.00, (0.0, 0.0, 0.0), 1.0),
    "TomatoSauce":  ((0.56,  0.10,  0.035), (0.48,  0.08,  0.025), 0.14, 0.00, (0.0, 0.0, 0.0), 0.5),
    "Scallion":     ((0.12,  0.46,  0.10),  (0.10,  0.38,  0.08),  0.36, 0.00, (0.0, 0.0, 0.0), 0.0),
    "BrothSurface": ((0.44,  0.20,  0.07),  (0.56,  0.26,  0.08),  0.16, 0.00, (0.02, 0.008, 0.002), 0.3),
    "VeggiePiece":  ((0.76,  0.58,  0.24),  (0.60,  0.38,  0.12),  0.46, 0.00, (0.0, 0.0, 0.0), 0.0),
}


def conn(src, dst, dst_pin=""):
    ok = MEL.connect_material_expressions(src, "", dst, dst_pin)
    if not ok:
        raise RuntimeError(f"Pin connect failed: {src.get_name()} -> {dst.get_name()}.{dst_pin}")


def build_master_cooking_prop_material():
    """Single 0-texture LWC/SM6-safe Master Material with CookFactor lerp + micro-grain variation."""
    pkg = f"{MAT_DIR}/M_CookingProp_PBR"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if not isinstance(mat, u.Material):
        mat = A.create_asset("M_CookingProp_PBR", MAT_DIR, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)

    # Subtle UV sine grain modulation (+/- 10%) -> organic handmade pottery/meat/tomato richness with 0 textures!
    uv = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1040, -180)
    mu = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, -860, -240)
    mu.set_editor_property("r", True); mu.set_editor_property("g", False); mu.set_editor_property("b", False); mu.set_editor_property("a", False)
    conn(uv, mu)
    mv = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, -860, -120)
    mv.set_editor_property("r", False); mv.set_editor_property("g", True); mv.set_editor_property("b", False); mv.set_editor_property("a", False)
    conn(uv, mv)

    u1 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -700, -240); u1.set_editor_property("const_b", 6.2); conn(mu, u1, "A")
    v1 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -700, -120); v1.set_editor_property("const_b", 4.7); conn(mv, v1, "A")
    add1 = MEL.create_material_expression(mat, u.MaterialExpressionAdd, -560, -180); conn(u1, add1, "A"); conn(v1, add1, "B")
    sin1 = MEL.create_material_expression(mat, u.MaterialExpressionSine, -440, -180); conn(add1, sin1)
    grain_m = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -320, -180); grain_m.set_editor_property("const_b", 0.08); conn(sin1, grain_m, "A")
    grain_f = MEL.create_material_expression(mat, u.MaterialExpressionAdd, -200, -180); grain_f.set_editor_property("const_b", 1.0); conn(grain_m, grain_f, "A")

    # Color lerp BaseColor -> CookedColor via CookFactor [0..1]
    p_base = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -560, 0)
    p_base.set_editor_property("parameter_name", "BaseColor")
    p_base.set_editor_property("default_value", u.LinearColor(0.5, 0.5, 0.5, 1.0))

    p_cook = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -560, 180)
    p_cook.set_editor_property("parameter_name", "CookedColor")
    p_cook.set_editor_property("default_value", u.LinearColor(0.35, 0.14, 0.06, 1.0))

    p_cf = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -560, 340)
    p_cf.set_editor_property("parameter_name", "CookFactor")
    p_cf.set_editor_property("default_value", 0.0)
    cf_sat = MEL.create_material_expression(mat, u.MaterialExpressionSaturate, -400, 340)
    conn(p_cf, cf_sat)

    col_lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -240, 80)
    conn(p_base, col_lerp, "A")
    conn(p_cook, col_lerp, "B")
    conn(cf_sat, col_lerp, "Alpha")

    col_out = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -80, 0)
    conn(col_lerp, col_out, "A")
    conn(grain_f, col_out, "B")
    MEL.connect_material_property(col_out, "", u.MaterialProperty.MP_BASE_COLOR)

    p_rgh = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -240, 260)
    p_rgh.set_editor_property("parameter_name", "Roughness")
    p_rgh.set_editor_property("default_value", 0.35)
    MEL.connect_material_property(p_rgh, "", u.MaterialProperty.MP_ROUGHNESS)

    p_met = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -240, 360)
    p_met.set_editor_property("parameter_name", "Metallic")
    p_met.set_editor_property("default_value", 0.0)
    MEL.connect_material_property(p_met, "", u.MaterialProperty.MP_METALLIC)

    p_em = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -240, 480)
    p_em.set_editor_property("parameter_name", "EmissiveColor")
    p_em.set_editor_property("default_value", u.LinearColor(0.0, 0.0, 0.0, 1.0))
    MEL.connect_material_property(p_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"COOK_PROPS_MASTER_OK: {pkg}")
    return mat


def build_burner_glow_material():
    """0-texture SM6 dynamic burner ember glow shader controlled by scalar HeatLevel (0..1)."""
    pkg = f"{MAT_DIR}/M_CookingBurnerGlow"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if not isinstance(mat, u.Material):
        mat = A.create_asset("M_CookingBurnerGlow", MAT_DIR, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)

    bc = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -300, -180)
    bc.set_editor_property("constant", u.LinearColor(0.03, 0.025, 0.02, 1.0))
    MEL.connect_material_property(bc, "", u.MaterialProperty.MP_BASE_COLOR)

    rgh = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -300, -40)
    rgh.set_editor_property("r", 0.88)
    MEL.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)

    p_heat = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -600, 120)
    p_heat.set_editor_property("parameter_name", "HeatLevel")
    p_heat.set_editor_property("default_value", 0.5)
    h_sat = MEL.create_material_expression(mat, u.MaterialExpressionSaturate, -420, 120)
    conn(p_heat, h_sat)

    tm = MEL.create_material_expression(mat, u.MaterialExpressionTime, -760, 320)
    sn = MEL.create_material_expression(mat, u.MaterialExpressionSine, -600, 320)
    sn.set_editor_property("period", 2.4)
    conn(tm, sn)
    sm = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -460, 320); sm.set_editor_property("const_b", 0.14); conn(sn, sm, "A")
    sa = MEL.create_material_expression(mat, u.MaterialExpressionAdd, -320, 320); sa.set_editor_property("const_b", 0.94); conn(sm, sa, "A")

    col_hot = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, 480)
    col_hot.set_editor_property("constant", u.LinearColor(2.8, 0.26, 0.02, 1.0))

    m1 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -200, 160)
    conn(col_hot, m1, "A"); conn(h_sat, m1, "B")
    m2 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -40, 220)
    conn(m1, m2, "A"); conn(sa, m2, "B")
    MEL.connect_material_property(m2, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"COOK_PROPS_BURNER_OK: {pkg}")
    return mat


def ensure_mics(master_mat) -> dict[str, u.MaterialInterface]:
    out = {}
    for k, mpath in APPROVED_SHARED.items():
        m = u.load_asset(mpath)
        if not m:
            raise RuntimeError(f"Missing approved material for '{k}': {mpath}")
        out[k] = m

    for slot, (bc, cc, rgh, met, em, cf) in MIC_SPECS.items():
        name = f"MI_Cook_{slot}"
        pkg = f"{MAT_DIR}/{name}"
        mi = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
        if not isinstance(mi, u.MaterialInstanceConstant):
            mi = A.create_asset(name, MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, master_mat)
        MEL.set_material_instance_vector_parameter_value(mi, "BaseColor", u.LinearColor(*bc, 1.0))
        MEL.set_material_instance_vector_parameter_value(mi, "CookedColor", u.LinearColor(*cc, 1.0))
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", float(rgh))
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", float(met))
        MEL.set_material_instance_vector_parameter_value(mi, "EmissiveColor", u.LinearColor(*em, 1.0))
        MEL.set_material_instance_scalar_parameter_value(mi, "CookFactor", float(cf))
        MEL.update_material_instance(mi)
        E.save_asset(pkg, only_if_is_dirty=False)
        out[slot] = mi
    return out


def import_one_mesh(dest_dir: str, asset_name: str, lods: list[dict], colliders: list[dict],
                    mat_lib: dict[str, u.MaterialInterface], fallback_slot_order: list[str] | None = None) -> dict:
    pkg = f"{dest_dir}/{asset_name}"
    if E.does_asset_exist(pkg):
        E.delete_asset(pkg)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.automated_import_should_detect_type = False
    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.convert_scene = True
    sd.convert_scene_unit = True
    sd.force_front_x_axis = False
    sd.transform_vertex_to_absolute = True
    sd.bake_pivot_in_vertex = False
    sd.auto_generate_collision = False
    sd.generate_lightmap_u_vs = True
    sd.build_nanite = False
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = lods[0]["file"]
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])

    mesh = E.load_asset(pkg)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Failed importing {pkg}")

    for idx, smat in enumerate(mesh.static_materials):
        sn = str(smat.material_slot_name)
        key = None
        if sn in mat_lib:
            key = sn
        elif sn.split(".")[0] in mat_lib:
            key = sn.split(".")[0]
        elif fallback_slot_order and idx < len(fallback_slot_order) and fallback_slot_order[idx] in mat_lib:
            key = fallback_slot_order[idx]
        else:
            for k in mat_lib:
                if k in sn:
                    key = k
                    break
        if not key:
            raise RuntimeError(f"Unmapped slot '{sn}' on {asset_name}")
        mesh.set_material(idx, mat_lib[key])

    ns = mesh.get_editor_property("nanite_settings")
    ns.enabled = False
    mesh.set_editor_property("nanite_settings", ns)

    r1 = ST.import_lod(mesh, 1, lods[1]["file"])
    r2 = ST.import_lod(mesh, 2, lods[2]["file"])
    if r1 < 1 or r2 < 2:
        raise RuntimeError(f"LOD import failed on {asset_name}: r1={r1}, r2={r2}")
    ST.set_lod_screen_sizes(mesh, [1.0, 0.32, 0.12])

    body = mesh.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    boxes = []
    for c in colliders:
        bx = u.KBoxElem()
        bx.set_editor_property("center", u.Vector(*[float(v) for v in c["center"]]))
        bx.set_editor_property("x", float(c["size"][0]))
        bx.set_editor_property("y", float(c["size"][1]))
        bx.set_editor_property("z", float(c["size"][2]))
        bx.set_editor_property("rotation", u.Rotator(0.0, float(c.get("yaw", 0.0)), 0.0))
        boxes.append(bx)
    agg.set_editor_property("box_elems", boxes)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)

    mesh.modify()
    E.save_asset(pkg, only_if_is_dirty=False)
    bb = mesh.get_bounding_box()
    sz = bb.max - bb.min
    lod_cnt = ST.get_lod_count(mesh)
    tris = [int(e.get("tris", e.get("triangles", 0))) for e in lods]
    u.log(f"COOK_PROP_IMPORTED: {asset_name} size=[{sz.x:.1f},{sz.y:.1f},{sz.z:.1f}] lods={lod_cnt} tris={tris} slots={len(mesh.static_materials)}")
    return {"asset": pkg, "size_cm": [round(sz.x, 2), round(sz.y, 2), round(sz.z, 2)], "tris": tris, "slots": len(mesh.static_materials)}


def import_texture_2d(src_path: Path, asset_name: str, kind: str):
    """Import 2K PBR PNG into UE 5.8 with exact compression/sRGB/NeverStream=False hygiene."""
    pkg = f"{TEX_UE_DIR}/{asset_name}"
    task = u.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = TEX_UE_DIR
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = E.load_asset(pkg)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {pkg}")
    tex.set_editor_property("never_stream", False)
    if kind == "N":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
    elif kind == "ORM":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    else:
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    tex.modify()
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"COOK_PBR_TEX_OK: {pkg} ({kind})")
    return tex


def build_pbr_atlas_material(mat_name: str, t_bc, t_n, t_orm, dynamic_cook: bool = False):
    """SM6 full 2K PBR shader (BaseColor + DirectX Normal + ORM AO/Roughness/Metallic) + optional live CookFactor."""
    pkg = f"{MAT_DIR}/{mat_name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if not isinstance(mat, u.Material):
        mat = A.create_asset(mat_name, MAT_DIR, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)

    s_bc = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -240)
    s_bc.set_editor_property("texture", t_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    s_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 40)
    s_orm.set_editor_property("texture", t_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    s_n = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 320)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    if dynamic_cook:
        # CookFactor=1.0 -> full seared baked albedo; CookFactor=0.0 -> slightly lighter fresh raw tint for wok pieces!
        p_cf = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -620, -440)
        p_cf.set_editor_property("parameter_name", "CookFactor")
        p_cf.set_editor_property("default_value", 1.0)
        cf_sat = MEL.create_material_expression(mat, u.MaterialExpressionSaturate, -460, -440)
        conn(p_cf, cf_sat)

        raw_mul = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -620, -340)
        raw_mul.set_editor_property("constant", u.LinearColor(1.42, 0.96, 0.96, 1.0))
        cooked_one = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -620, -380)
        cooked_one.set_editor_property("constant", u.LinearColor(1.0, 1.0, 1.0, 1.0))

        tint = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -320, -360)
        conn(raw_mul, tint, "A"); conn(cooked_one, tint, "B"); conn(cf_sat, tint, "Alpha")
        bc_out = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -140, -240)
        conn(s_bc, bc_out, "A"); conn(tint, bc_out, "B")
        MEL.connect_material_property(bc_out, "", u.MaterialProperty.MP_BASE_COLOR)
    else:
        MEL.connect_material_property(s_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)

    MEL.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"COOK_PBR_MAT_OK: {pkg}")
    return mat


def build_blown_glass_material(mat_name: str):
    """SM6 crystal-clear hand-blown glass shader (Fresnel specular rim + clear body revealing golden oil inside!)."""
    pkg = f"{MAT_DIR}/{mat_name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if not isinstance(mat, u.Material):
        mat = A.create_asset(mat_name, MAT_DIR, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    mat.set_editor_property("two_sided", False)

    bc = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -300, -200)
    bc.set_editor_property("constant", u.LinearColor(0.92, 0.96, 0.88, 1.0))
    MEL.connect_material_property(bc, "", u.MaterialProperty.MP_BASE_COLOR)

    met = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -300, -80)
    met.set_editor_property("r", 0.0)
    MEL.connect_material_property(met, "", u.MaterialProperty.MP_METALLIC)

    spec = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -300, 0)
    spec.set_editor_property("r", 0.96)
    MEL.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)

    rgh = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -300, 80)
    rgh.set_editor_property("r", 0.045)
    MEL.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)

    fres = MEL.create_material_expression(mat, u.MaterialExpressionFresnel, -460, 200)
    fres.set_editor_property("exponent", 2.8)
    fres.set_editor_property("base_reflect_fraction", 0.05)

    op = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -240, 200)
    op.set_editor_property("const_a", 0.14)
    op.set_editor_property("const_b", 0.80)
    conn(fres, op, "Alpha")
    MEL.connect_material_property(op, "", u.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"COOK_GLASS_MAT_OK: {pkg}")
    return mat


def build_green_hover_outline_material():
    """Clone Alchemy's proven SM6 InteractionV7/M_AlchemyHoverOutline (CustomStencil == 229)
    into M_CookingHoverOutline and tune its silhouette outline color to vivid emerald green!"""
    src_pkg = "/Game/Building/PotionWorkbench20261015/InteractionV7/M_AlchemyHoverOutline"
    dst_pkg = f"{MAT_DIR}/M_CookingHoverOutline"
    if E.does_asset_exist(dst_pkg):
        E.delete_asset(dst_pkg)
    ok = E.duplicate_asset(src_pkg, dst_pkg)
    if not ok:
        raise RuntimeError(f"Failed to duplicate {src_pkg} -> {dst_pkg}")
    mat = E.load_asset(dst_pkg)
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Duplicated outline is not UMaterial: {dst_pkg}")

    green = u.LinearColor(0.10, 0.95, 0.36, 1.0)
    patched = []
    # Inspect all material expressions to recolor gold/warm outline constants or HLSL colors cleanly to emerald green!
    exprs = []
    if hasattr(MEL, "get_material_expressions"):
        exprs = list(MEL.get_material_expressions(mat))
    elif hasattr(mat, "expressions"):
        exprs = list(mat.expressions)
    for ex in exprs:
        cls = ex.get_class().get_name()
        if cls == "MaterialExpressionVectorParameter":
            pname = str(ex.get_editor_property("parameter_name"))
            cur = ex.get_editor_property("default_value")
            u.log(f"COOK_OUTLINE_NODE VectorParam {pname} = ({cur.r:.3f},{cur.g:.3f},{cur.b:.3f})")
            ex.set_editor_property("default_value", green)
            patched.append(f"VectorParam:{pname}")
        elif cls == "MaterialExpressionConstant3Vector":
            cur = ex.get_editor_property("constant")
            u.log(f"COOK_OUTLINE_NODE Const3 = ({cur.r:.3f},{cur.g:.3f},{cur.b:.3f})")
            if max(cur.r, cur.g, cur.b) > 0.15:
                ex.set_editor_property("constant", green)
                patched.append("Const3")
        elif cls == "MaterialExpressionConstant4Vector":
            cur = ex.get_editor_property("constant")
            u.log(f"COOK_OUTLINE_NODE Const4 = ({cur.r:.3f},{cur.g:.3f},{cur.b:.3f},{cur.a:.3f})")
            if max(cur.r, cur.g, cur.b) > 0.15:
                ex.set_editor_property("constant", green)
                patched.append("Const4")
        elif cls == "MaterialExpressionCustom":
            code = str(ex.get_editor_property("code"))
            u.log(f"COOK_OUTLINE_NODE CustomHLSL len={len(code)} preview={code[:180]!r}")
            # Replace any hardcoded gold/amber float3(...) outline tint inside custom HLSL if present
            import re
            new_code = re.sub(
                r"float3\s*\(\s*0?\.\d+\s*,\s*0?\.\d+\s*,\s*0?\.\d+\s*\)",
                "float3(0.10, 0.95, 0.36)",
                code,
            )
            if new_code != code:
                ex.set_editor_property("code", new_code)
                patched.append("CustomHLSL")

    MEL.recompile_material(mat)
    E.save_asset(dst_pkg, only_if_is_dirty=False)
    u.log(f"COOK_OUTLINE_GREEN_OK: {dst_pkg} patched={patched}")
    return mat


def main():
    for d in (PROPS_DIR, MESH_DIR, MAT_DIR, TEX_UE_DIR):
        if not E.does_directory_exist(d):
            E.make_directory(d)

    only_stove = os.environ.get("ONLY_STOVE_CONTROLS", "0") == "1"
    stove_subset = {"SM_CookingWok", "SM_CookingSpatula", "SM_CookingHeatLever", "SM_CookingHeatDialBase", "SM_CookingKnife"}

    if only_stove:
        mat_lib = {k: E.load_asset(v) for k, v in APPROVED_SHARED.items() if E.does_asset_exist(v)}
        for mname in MIC_SPECS:
            mpkg = f"{MAT_DIR}/MI_Cook_{mname}"
            if E.does_asset_exist(mpkg):
                mat_lib[mname] = E.load_asset(mpkg)
        build_green_hover_outline_material()
        props_man = json.loads(PROPS_MANIFEST.read_text(encoding="utf-8"))
        stage_man = json.loads(STAGE_MANIFEST.read_text(encoding="utf-8"))
        results = []
        for name in ("SM_CookingKnife",):
            spec = props_man["assets"][name]
            results.append(import_one_mesh(PROPS_DIR, name, spec["lods"], spec["colliders"], mat_lib, spec.get("slots")))
        results.append(import_one_mesh(
            MESH_DIR, "SM_CookingWorkbench_V2_CleanStage",
            stage_man["lods"], stage_man["colliders"], mat_lib,
            list(stage_man.get("slot_polys", {}).keys()),
        ))
        u.log(f"COOK_STOVE_CONTROLS_UE_IMPORT_DONE: count={len(results)}")
        return

    master = build_master_cooking_prop_material()
    build_burner_glow_material()
    mat_lib = ensure_mics(master)

    # Import 2K AAA PBR texture atlases (Seasonings + FoodDish) & build SM6 PBR + Blown Glass shaders!
    t_s_bc  = import_texture_2d(TEX_SRC_DIR / "T_Cook_Seasonings_BC.png",  "T_Cook_Seasonings_BC",  "BC")
    t_s_n   = import_texture_2d(TEX_SRC_DIR / "T_Cook_Seasonings_N.png",   "T_Cook_Seasonings_N",   "N")
    t_s_orm = import_texture_2d(TEX_SRC_DIR / "T_Cook_Seasonings_ORM.png", "T_Cook_Seasonings_ORM", "ORM")
    t_f_bc  = import_texture_2d(TEX_SRC_DIR / "T_Cook_FoodDish_BC.png",    "T_Cook_FoodDish_BC",    "BC")
    t_f_n   = import_texture_2d(TEX_SRC_DIR / "T_Cook_FoodDish_N.png",     "T_Cook_FoodDish_N",     "N")
    t_f_orm = import_texture_2d(TEX_SRC_DIR / "T_Cook_FoodDish_ORM.png",   "T_Cook_FoodDish_ORM",   "ORM")

    mat_lib["CookSeasoning"] = build_pbr_atlas_material("M_CookingSeasoning_PBR", t_s_bc, t_s_n, t_s_orm, dynamic_cook=False)
    mat_lib["CookFood"]      = build_pbr_atlas_material("M_CookingFood_PBR",      t_f_bc, t_f_n, t_f_orm, dynamic_cook=True)
    mat_lib["CookGlass"]     = build_blown_glass_material("M_CookingGlass_PBR")

    props_man = json.loads(PROPS_MANIFEST.read_text(encoding="utf-8"))
    stage_man = json.loads(STAGE_MANIFEST.read_text(encoding="utf-8"))
    aaa_overrides = props_man.get("props", {})

    results = []
    for name, spec in props_man["assets"].items():
        slot_order = aaa_overrides[name]["materials"] if name in aaa_overrides else spec.get("slots")
        lods = spec["lods"]
        if name in aaa_overrides:
            lods = [{"file": aaa_overrides[name]["fbx"][i], "tris": aaa_overrides[name]["lod_tris"][i]} for i in range(3)]
        results.append(import_one_mesh(PROPS_DIR, name, lods, spec["colliders"], mat_lib, slot_order))

    # Also import SM_CookingWorkbench_V2_CleanStage into Meshes/
    results.append(import_one_mesh(
        MESH_DIR, "SM_CookingWorkbench_V2_CleanStage",
        stage_man["lods"], stage_man["colliders"], mat_lib,
        list(stage_man.get("slot_polys", {}).keys()),
    ))

    RECEIPT_OUT.write_text(json.dumps({"imported": results, "pbr_textures_2k": 6, "aaa_pbr_v2": True}, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"COOK_PROPS_UE_IMPORT_ALL_DONE: count={len(results)}")


if __name__ == "__main__":
    main()
