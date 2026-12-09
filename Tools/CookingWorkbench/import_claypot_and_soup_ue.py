"""UE 5.8 Headless Importer — Chinese Clay Casserole Pot, Steamed/Stewed Veggie Piece & Heightmap Vegetable Meat Soup (V3.8).

Imports into /Game/Building/CookingWorkbench20261207/{Textures,Materials,Props} (already in DefaultGame.ini AlwaysCook):
  - 2K Linear-Light Calibrated PBR Textures (NeverStream=False, exact TC/SamplerType parity):
      * T_Cook_ClayPot_{BC,N,ORM}
      * T_Dish_VegMeatSoup_{BC,N,ORM,HMask}
  - Materials:
      * M_CookingClayPot_PBR (SM6 2K PBR clay-pot glaze + unglazed fire-clay + stoneware + braised veggie)
      * MI_Cook_Dish_VegMeatSoup (MaterialInstanceConstant of M_CookingDishRelief_PBR w/ BumpOffset parallax + satin wet glaze)
  - 4 3-LOD Non-Nanite Static Meshes (KBoxElem + CTF_USE_SIMPLE_AND_COMPLEX):
      * SM_CookingClayPot
      * SM_CookingClayPotLid
      * SM_CookingPiece_Veggie
      * SM_Dish_VegetableMeatSoup
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
import unreal as u

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import import_cooking_props_ue as base_imp

MANIFEST_PATH = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Export/claypot_soup_manifest.json")
TEX_SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/ClayPotAndSoup")
HM_TEX_DIR = TEX_SRC_DIR
ICON_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Icons/dish_vegetable_meat_soup.png")
ICON_GAME_DST = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/CookingWorkbench20261207/dish_vegetable_meat_soup.png")
RECEIPT_OUT = Path(r"F:/FPSGAMEData/ArtProduction/CookingWorkbench20261207/ue_import_claypot_soup_receipt.json")

PROPS_DIR = base_imp.PROPS_DIR
MAT_DIR = base_imp.MAT_DIR
TEX_UE_DIR = base_imp.TEX_UE_DIR

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary


def ensure_soup_mic(name: str, master_mat, t_bc, t_n, t_orm, t_hmask):
    pkg = f"{MAT_DIR}/{name}"
    mi = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if not isinstance(mi, u.MaterialInstanceConstant):
        mi = A.create_asset(name, MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, master_mat)
    MEL.set_material_instance_texture_parameter_value(mi, "BaseColorTex", t_bc)
    MEL.set_material_instance_texture_parameter_value(mi, "NormalTex", t_n)
    MEL.set_material_instance_texture_parameter_value(mi, "ORMTex", t_orm)
    MEL.set_material_instance_texture_parameter_value(mi, "HMaskTex", t_hmask)
    MEL.set_material_instance_scalar_parameter_value(mi, "ParallaxHeightRatio", 0.014)
    MEL.set_material_instance_scalar_parameter_value(mi, "ClearCoatStrength", 0.42)
    MEL.set_material_instance_scalar_parameter_value(mi, "ClearCoatRoughness", 0.24)
    MEL.update_material_instance(mi)
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"COOK_SOUP_DISH_MIC_OK: {pkg}")
    return mi


def main():
    for d in (PROPS_DIR, MAT_DIR, TEX_UE_DIR):
        if not E.does_directory_exist(d):
            E.make_directory(d)

    # 1. Sync 512px dish icon cleanly into ColdSteelData
    if ICON_SRC.exists():
        ICON_GAME_DST.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ICON_SRC, ICON_GAME_DST)
        u.log(f"COOK_SOUP_ICON_SYNCED: {ICON_GAME_DST}")

    # 2. Import 2K ClayPot & VegMeatSoup PBR + HMask textures
    cp_bc  = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_ClayPot_BC.png",        "T_Cook_ClayPot_BC",        "BC")
    cp_n   = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_ClayPot_N.png",         "T_Cook_ClayPot_N",         "N")
    cp_orm = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_ClayPot_ORM.png",       "T_Cook_ClayPot_ORM",       "ORM")

    sp_bc  = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_VegMeatSoup_BC.png",     "T_Dish_VegMeatSoup_BC",    "BC")
    sp_n   = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_VegMeatSoup_N.png",      "T_Dish_VegMeatSoup_N",     "N")
    sp_orm = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_VegMeatSoup_ORM.png",    "T_Dish_VegMeatSoup_ORM",   "ORM")
    sp_hm  = base_imp.import_texture_2d(HM_TEX_DIR / "T_Dish_VegMeatSoup_HMask.png",  "T_Dish_VegMeatSoup_HMask", "ORM")

    # 3. Build M_CookingClayPot_PBR & MI_Cook_Dish_VegMeatSoup
    m_claypot = base_imp.build_pbr_atlas_material("M_CookingClayPot_PBR", cp_bc, cp_n, cp_orm, dynamic_cook=False)

    master_relief = E.load_asset(f"{MAT_DIR}/M_CookingDishRelief_PBR")
    m_food = E.load_asset(f"{MAT_DIR}/M_CookingFood_PBR")
    if not master_relief or not m_food:
        raise RuntimeError("Missing existing M_CookingDishRelief_PBR or M_CookingFood_PBR")

    mi_soup = ensure_soup_mic("MI_Cook_Dish_VegMeatSoup", master_relief, sp_bc, sp_n, sp_orm, sp_hm)

    mat_lib = {
        "CookClayPot": m_claypot,
        "DishVegMeatSoup": mi_soup,
        "CookFood": m_food,
    }

    # 4. Import all 4 3-LOD Non-Nanite meshes cleanly
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    results = []
    for name, spec in man["assets"].items():
        results.append(base_imp.import_one_mesh(PROPS_DIR, name, spec["lods"], spec["colliders"], mat_lib, spec.get("slots")))

    RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_OUT.write_text(json.dumps({
        "imported": results,
        "materials": [f"{MAT_DIR}/M_CookingClayPot_PBR", f"{MAT_DIR}/MI_Cook_Dish_VegMeatSoup"],
        "textures": [
            f"{TEX_UE_DIR}/T_Cook_ClayPot_BC", f"{TEX_UE_DIR}/T_Cook_ClayPot_N", f"{TEX_UE_DIR}/T_Cook_ClayPot_ORM",
            f"{TEX_UE_DIR}/T_Dish_VegMeatSoup_BC", f"{TEX_UE_DIR}/T_Dish_VegMeatSoup_N",
            f"{TEX_UE_DIR}/T_Dish_VegMeatSoup_ORM", f"{TEX_UE_DIR}/T_Dish_VegMeatSoup_HMask",
        ],
        "icon": str(ICON_GAME_DST),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"UE_CLAYPOT_SOUP_IMPORT_DONE: count={len(results)}")


if __name__ == "__main__":
    main()
