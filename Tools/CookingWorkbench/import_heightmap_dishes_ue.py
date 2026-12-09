"""UE 5.8 Headless Importer — Terrain-Heightmap-Driven Culinary Relief Dishes & Upgraded Wok Pieces (V3.7).

Imports into /Game/Building/CookingWorkbench20261207/{Textures,Materials,Props} (already in DefaultGame.ini AlwaysCook):
  - 2K PBR + 1K Height/Wetness Masks (NeverStream=False, exact TC/SamplerType parity per ground-material-layered-20260918.md):
      * T_Dish_TomatoEggs_{BC,N,ORM,HMask}
      * T_Dish_TomatoPork_{BC,N,ORM,HMask}
      * Re-imports upgraded T_Cook_EggAndDish_{BC,N,ORM} (frothy cooked scrambled egg curd BL tile)
  - Master SM6 Culinary Relief Shader: M_CookingDishRelief_PBR (MSM_ClearCoat + BumpOffset height parallax + Wet Glaze!)
  - Material Instances: MI_Cook_Dish_TomatoEggs, MI_Cook_Dish_TomatoPork
  - 4 Upgraded 3-LOD Non-Nanite Static Meshes (KBoxElem + CTF_USE_SIMPLE_AND_COMPLEX):
      * SM_Dish_TomatoScrambledEggs (Heightmap-displaced relief + tiny 3D crown scallions)
      * SM_Dish_TomatoStirFryPork   (Heightmap-displaced relief + tiny 3D crown scallions)
      * SM_CookingPiece_Egg         (Craggy foamy wok-scrambled egg curd chunk)
      * SM_CookingPiece_Tomato      (Softened juicy stewed tomato chunk)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import unreal as u

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import import_cooking_props_ue as base_imp

MANIFEST_PATH = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Export/heightmap_dishes_manifest.json")
HM_TEX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/HeightmapDishes")
BASE_TEX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Textures")
RECEIPT_OUT = Path(r"F:/FPSGAMEData/ArtProduction/CookingWorkbench20261207/ue_import_heightmap_dishes_receipt.json")

PROPS_DIR = base_imp.PROPS_DIR
MAT_DIR = base_imp.MAT_DIR
TEX_UE_DIR = base_imp.TEX_UE_DIR

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary


def build_heightmap_dish_master_material(def_bc, def_n, def_orm, def_hmask):
    """SM6 Heightmap-Driven Culinary Relief Master Material (MSM_ClearCoat + BumpOffset Height Parallax!).
    Strictly respects UE5 UTexture::GetMaterialType() sampler rules (0 sampler mismatches, 0 custom HLSL loops!).
    """
    mat_name = "M_CookingDishRelief_PBR"
    pkg = f"{MAT_DIR}/{mat_name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if not isinstance(mat, u.Material):
        mat = A.create_asset(mat_name, MAT_DIR, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)

    # Base UV + Height sampling for BumpOffset parallax micro-relief!
    uv0 = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1180, -120)

    t_h0 = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -960, -280)
    t_h0.set_editor_property("parameter_name", "HMaskTex")
    t_h0.set_editor_property("texture", def_hmask)
    t_h0.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(uv0, "", t_h0, "UVs")

    p_hratio = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -960, -60)
    p_hratio.set_editor_property("parameter_name", "ParallaxHeightRatio")
    p_hratio.set_editor_property("default_value", 0.016)

    bump = MEL.create_material_expression(mat, u.MaterialExpressionBumpOffset, -700, -140)
    bump.set_editor_property("reference_plane", 0.5)
    MEL.connect_material_expressions(uv0, "", bump, "Coordinate")
    MEL.connect_material_expressions(t_h0, "R", bump, "Height")
    MEL.connect_material_expressions(p_hratio, "", bump, "HeightRatioInput")

    # Parallax-offset PBR texture samples (exact sampler types!)
    t_bc = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -440, -340)
    t_bc.set_editor_property("parameter_name", "BaseColorTex")
    t_bc.set_editor_property("texture", def_bc)
    t_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    MEL.connect_material_expressions(bump, "", t_bc, "UVs")

    t_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -440, -60)
    t_orm.set_editor_property("parameter_name", "ORMTex")
    t_orm.set_editor_property("texture", def_orm)
    t_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(bump, "", t_orm, "UVs")

    t_n = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -440, 220)
    t_n.set_editor_property("parameter_name", "NormalTex")
    t_n.set_editor_property("texture", def_n)
    t_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    MEL.connect_material_expressions(bump, "", t_n, "UVs")

    t_h1 = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -440, 480)
    t_h1.set_editor_property("parameter_name", "HMaskTex")
    t_h1.set_editor_property("texture", def_hmask)
    t_h1.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(bump, "", t_h1, "UVs")

    # Subtle cavity AO tint into BaseColor for luscious juicy crevice depth (never dark/muddy!)
    ao_lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -180, -240)
    ao_lerp.set_editor_property("const_a", 0.72)
    ao_lerp.set_editor_property("const_b", 1.0)
    MEL.connect_material_expressions(t_orm, "R", ao_lerp, "Alpha")

    bc_out = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -40, -300)
    MEL.connect_material_expressions(t_bc, "RGB", bc_out, "A")
    MEL.connect_material_expressions(ao_lerp, "", bc_out, "B")
    MEL.connect_material_property(bc_out, "", u.MaterialProperty.MP_BASE_COLOR)

    # Dielectric Metallic = 0.0
    met0 = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -180, -100)
    met0.set_editor_property("r", 0.0)
    MEL.connect_material_property(met0, "", u.MaterialProperty.MP_METALLIC)

    # Dynamic Wet-Oil Specular Boost: lerp(0.42, 0.92, WetMask)
    spec_lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -160, 40)
    spec_lerp.set_editor_property("const_a", 0.42)
    spec_lerp.set_editor_property("const_b", 0.92)
    MEL.connect_material_expressions(t_h1, "G", spec_lerp, "Alpha")
    MEL.connect_material_property(spec_lerp, "", u.MaterialProperty.MP_SPECULAR)

    # Base Roughness modulated softly by WetMask (glistening braised oil sheen) + Cavity AO + DirectX Normal
    p_cc = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -220, 400)
    p_cc.set_editor_property("parameter_name", "ClearCoatStrength")
    p_cc.set_editor_property("default_value", 0.62)

    p_ccr = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -220, 520)
    p_ccr.set_editor_property("parameter_name", "ClearCoatRoughness")
    p_ccr.set_editor_property("default_value", 0.15)

    mp_cc0 = getattr(u.MaterialProperty, "MP_CLEAR_COAT", None)
    mp_cc1 = getattr(u.MaterialProperty, "MP_CLEAR_COAT_ROUGHNESS", None)
    if mp_cc0 is not None and mp_cc1 is not None:
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
        MEL.connect_material_property(t_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
        cc_mul = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -40, 460)
        MEL.connect_material_expressions(t_h1, "G", cc_mul, "A")
        MEL.connect_material_expressions(p_cc, "", cc_mul, "B")
        MEL.connect_material_property(cc_mul, "", mp_cc0)
        MEL.connect_material_property(p_ccr, "", mp_cc1)
        u.log("COOK_HEIGHTMAP_DISH_MODE=MSM_CLEAR_COAT")
    else:
        # UE 5.8 Substrate-clean DefaultLit path: blends ORM.G roughness toward ClearCoatRoughness (0.15) by WetMask * ClearCoatStrength!
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        glaze_a = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -200, 260)
        MEL.connect_material_expressions(t_h1, "G", glaze_a, "A")
        MEL.connect_material_expressions(p_cc, "", glaze_a, "B")
        rgh_lerp = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -40, 180)
        MEL.connect_material_expressions(t_orm, "G", rgh_lerp, "A")
        MEL.connect_material_expressions(p_ccr, "", rgh_lerp, "B")
        MEL.connect_material_expressions(glaze_a, "", rgh_lerp, "Alpha")
        MEL.connect_material_property(rgh_lerp, "", u.MaterialProperty.MP_ROUGHNESS)
        u.log("COOK_HEIGHTMAP_DISH_MODE=MSM_DEFAULT_LIT_WETGLAZE")

    MEL.connect_material_property(t_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(t_n, "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"COOK_HEIGHTMAP_DISH_MASTER_OK: {pkg}")
    return mat


def ensure_dish_mic(name: str, master_mat, t_bc, t_n, t_orm, t_hmask):
    pkg = f"{MAT_DIR}/{name}"
    mi = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if not isinstance(mi, u.MaterialInstanceConstant):
        mi = A.create_asset(name, MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, master_mat)
    MEL.set_material_instance_texture_parameter_value(mi, "BaseColorTex", t_bc)
    MEL.set_material_instance_texture_parameter_value(mi, "NormalTex", t_n)
    MEL.set_material_instance_texture_parameter_value(mi, "ORMTex", t_orm)
    MEL.set_material_instance_texture_parameter_value(mi, "HMaskTex", t_hmask)
    MEL.set_material_instance_scalar_parameter_value(mi, "ParallaxHeightRatio", 0.015)
    MEL.set_material_instance_scalar_parameter_value(mi, "ClearCoatStrength", 0.62)
    MEL.set_material_instance_scalar_parameter_value(mi, "ClearCoatRoughness", 0.15)
    MEL.update_material_instance(mi)
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"COOK_HEIGHTMAP_DISH_MIC_OK: {pkg}")
    return mi


def main():
    for d in (PROPS_DIR, MAT_DIR, TEX_UE_DIR):
        if not E.does_directory_exist(d):
            E.make_directory(d)

    # 1. Import 2K Heightmap Dish PBR + HMask textures for BOTH dishes
    te_bc  = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_TomatoEggs_BC.png",    "T_Dish_TomatoEggs_BC",    "BC")
    te_n   = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_TomatoEggs_N.png",     "T_Dish_TomatoEggs_N",     "N")
    te_orm = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_TomatoEggs_ORM.png",   "T_Dish_TomatoEggs_ORM",   "ORM")
    te_hm  = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_TomatoEggs_HMask.png", "T_Dish_TomatoEggs_HMask", "ORM")

    tp_bc  = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_TomatoPork_BC.png",    "T_Dish_TomatoPork_BC",    "BC")
    tp_n   = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_TomatoPork_N.png",     "T_Dish_TomatoPork_N",     "N")
    tp_orm = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_TomatoPork_ORM.png",   "T_Dish_TomatoPork_ORM",   "ORM")
    tp_hm  = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_TomatoPork_HMask.png", "T_Dish_TomatoPork_HMask", "ORM")

    # Refresh T_Cook_EggAndDish & T_Cook_FoodDish so wok pieces and crown scallions share exact calibrated saturation!
    base_imp.import_texture_2d(BASE_TEX_DIR / "T_Cook_EggAndDish_BC.png",  "T_Cook_EggAndDish_BC",  "BC")
    base_imp.import_texture_2d(BASE_TEX_DIR / "T_Cook_EggAndDish_N.png",   "T_Cook_EggAndDish_N",   "N")
    base_imp.import_texture_2d(BASE_TEX_DIR / "T_Cook_EggAndDish_ORM.png", "T_Cook_EggAndDish_ORM", "ORM")
    base_imp.import_texture_2d(BASE_TEX_DIR / "T_Cook_FoodDish_BC.png",    "T_Cook_FoodDish_BC",    "BC")
    base_imp.import_texture_2d(BASE_TEX_DIR / "T_Cook_FoodDish_N.png",     "T_Cook_FoodDish_N",     "N")
    base_imp.import_texture_2d(BASE_TEX_DIR / "T_Cook_FoodDish_ORM.png",   "T_Cook_FoodDish_ORM",   "ORM")

    # 2. Build SM6 ClearCoat + BumpOffset Master Material & 2 Dish MICs
    master = build_heightmap_dish_master_material(te_bc, te_n, te_orm, te_hm)
    mi_eggs = ensure_dish_mic("MI_Cook_Dish_TomatoEggs", master, te_bc, te_n, te_orm, te_hm)
    mi_pork = ensure_dish_mic("MI_Cook_Dish_TomatoPork", master, tp_bc, tp_n, tp_orm, tp_hm)

    m_food = E.load_asset(f"{MAT_DIR}/M_CookingFood_PBR")
    m_egg = E.load_asset(f"{MAT_DIR}/M_CookingEgg_PBR")
    if not m_food or not m_egg:
        raise RuntimeError("Missing existing M_CookingFood_PBR or M_CookingEgg_PBR")

    mat_lib = {
        "CookFood": m_food,
        "CookEgg": m_egg,
        "DishTomatoEggs": mi_eggs,
        "DishTomatoPork": mi_pork,
    }

    # 3. Import all 4 upgraded 3-LOD meshes cleanly in place
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    results = []
    for name, spec in man["assets"].items():
        results.append(base_imp.import_one_mesh(PROPS_DIR, name, spec["lods"], spec["colliders"], mat_lib, spec.get("slots")))

    RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_OUT.write_text(json.dumps({
        "imported": results,
        "master_material": f"{MAT_DIR}/M_CookingDishRelief_PBR",
        "dish_mics": [f"{MAT_DIR}/MI_Cook_Dish_TomatoEggs", f"{MAT_DIR}/MI_Cook_Dish_TomatoPork"],
        "textures": [
            f"{TEX_UE_DIR}/T_Dish_TomatoEggs_BC", f"{TEX_UE_DIR}/T_Dish_TomatoEggs_N",
            f"{TEX_UE_DIR}/T_Dish_TomatoEggs_ORM", f"{TEX_UE_DIR}/T_Dish_TomatoEggs_HMask",
            f"{TEX_UE_DIR}/T_Dish_TomatoPork_BC", f"{TEX_UE_DIR}/T_Dish_TomatoPork_N",
            f"{TEX_UE_DIR}/T_Dish_TomatoPork_ORM", f"{TEX_UE_DIR}/T_Dish_TomatoPork_HMask",
        ],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"UE_HEIGHTMAP_DISHES_IMPORT_DONE: count={len(results)}")


if __name__ == "__main__":
    main()
