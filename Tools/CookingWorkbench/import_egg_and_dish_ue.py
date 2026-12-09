"""UE 5.8 Headless Incremental Importer — Fresh Egg, Wok Egg Curd Piece & Tomato Scrambled Eggs Dish (V3.6).

Imports into /Game/Building/CookingWorkbench20261207/{Textures,Materials,Props} (already in DefaultGame.ini AlwaysCook):
  - Textures (2K PBR, NeverStream=False): T_Cook_EggAndDish_BC, T_Cook_EggAndDish_N, T_Cook_EggAndDish_ORM
  - Material (SM6, live CookFactor):      M_CookingEgg_PBR (default CookFactor=1.0 -> exact 1:1 PBR albedo)
  - 3-LOD Non-Nanite Meshes (KBoxElem + CTF_USE_SIMPLE_AND_COMPLEX):
      * SM_Ingredient_Egg              (slot: CookEgg)
      * SM_CookingPiece_Egg            (slot: CookEgg)
      * SM_Dish_TomatoScrambledEggs    (slots: CookFood, CookEgg)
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

MANIFEST_PATH = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Export/egg_dish_manifest.json")
TEX_SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Textures")
RECEIPT_OUT = Path(r"F:/FPSGAMEData/ArtProduction/CookingWorkbench20261207/ue_import_egg_dish_receipt.json")

PROPS_DIR = base_imp.PROPS_DIR
MAT_DIR = base_imp.MAT_DIR
TEX_UE_DIR = base_imp.TEX_UE_DIR

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary


def build_egg_pbr_material(mat_name: str, t_bc, t_n, t_orm):
    """SM6 2K PBR shader for eggshell/straw/bowl + fluffy golden scrambled egg curds with live CookFactor!
    CookFactor=1.0 (default) -> 1.0x exact baked PBR albedo (for bowl, eggshell & plated dish).
    CookFactor=0.0 (freshly poured egg in wok) -> paler silky raw-setting yolk tint (1.06, 1.05, 1.24)
    that warms & caramelizes smoothly to full golden curds as the player tosses the wok!
    """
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

    p_cf = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -620, -440)
    p_cf.set_editor_property("parameter_name", "CookFactor")
    p_cf.set_editor_property("default_value", 1.0)
    cf_sat = MEL.create_material_expression(mat, u.MaterialExpressionSaturate, -460, -440)
    base_imp.conn(p_cf, cf_sat)

    raw_mul = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -620, -340)
    raw_mul.set_editor_property("constant", u.LinearColor(1.06, 1.05, 1.24, 1.0))
    cooked_one = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -620, -380)
    cooked_one.set_editor_property("constant", u.LinearColor(1.0, 1.0, 1.0, 1.0))

    tint = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -320, -360)
    base_imp.conn(raw_mul, tint, "A")
    base_imp.conn(cooked_one, tint, "B")
    base_imp.conn(cf_sat, tint, "Alpha")

    bc_out = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -140, -240)
    base_imp.conn(s_bc, bc_out, "A")
    base_imp.conn(tint, bc_out, "B")

    MEL.connect_material_property(bc_out, "", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"COOK_EGG_PBR_MAT_OK: {pkg}")
    return mat


def main():
    for d in (PROPS_DIR, MAT_DIR, TEX_UE_DIR):
        if not E.does_directory_exist(d):
            E.make_directory(d)

    t_bc = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_EggAndDish_BC.png", "T_Cook_EggAndDish_BC", "BC")
    t_n = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_EggAndDish_N.png", "T_Cook_EggAndDish_N", "N")
    t_orm = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_EggAndDish_ORM.png", "T_Cook_EggAndDish_ORM", "ORM")

    m_egg = build_egg_pbr_material("M_CookingEgg_PBR", t_bc, t_n, t_orm)
    m_food = E.load_asset(f"{MAT_DIR}/M_CookingFood_PBR")
    if not m_food:
        raise RuntimeError(f"Missing existing M_CookingFood_PBR at {MAT_DIR}/M_CookingFood_PBR")

    mat_lib = {
        "CookEgg": m_egg,
        "CookFood": m_food,
    }

    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    results = []
    for name, spec in man["assets"].items():
        results.append(base_imp.import_one_mesh(PROPS_DIR, name, spec["lods"], spec["colliders"], mat_lib, spec.get("slots")))

    RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_OUT.write_text(json.dumps({
        "imported": results,
        "textures": [
            f"{TEX_UE_DIR}/T_Cook_EggAndDish_BC",
            f"{TEX_UE_DIR}/T_Cook_EggAndDish_N",
            f"{TEX_UE_DIR}/T_Cook_EggAndDish_ORM",
        ],
        "material": f"{MAT_DIR}/M_CookingEgg_PBR",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"UE_EGG_IMPORT_ALL_DONE: count={len(results)}")


if __name__ == "__main__":
    main()
