"""UE 5.8 Headless Importer — Medieval Brass & Blown-Glass Cooking Hourglass (V3.9).

Imports into /Game/Building/CookingWorkbench20261207/{Textures,Materials,Props} (already in DefaultGame.ini AlwaysCook):
  - 2K Linear-Light Calibrated PBR Atlas (NeverStream=False):
      * T_Cook_Hourglass_{BC,N,ORM}
  - Material:
      * M_CookingHourglass_PBR (SM6 2K PBR burnished antique brass + golden quartz sand)
      * Reuses existing M_CookingBlownGlass for the hand-blown double-bulb glass ampoule!
  - 4 Modular 3-LOD Non-Nanite Static Meshes (KBoxElem + CTF_USE_SIMPLE_AND_COMPLEX):
      * SM_CookingHourglassFrame
      * SM_CookingHourglassSandUpper
      * SM_CookingHourglassSandLower
      * SM_CookingHourglassStream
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

MANIFEST_PATH = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Export/hourglass_manifest.json")
TEX_SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Hourglass")
RECEIPT_OUT = Path(r"F:/FPSGAMEData/ArtProduction/CookingWorkbench20261207/ue_import_hourglass_receipt.json")

PROPS_DIR = base_imp.PROPS_DIR
MAT_DIR = base_imp.MAT_DIR
TEX_UE_DIR = base_imp.TEX_UE_DIR

E = u.EditorAssetLibrary


def main():
    for d in (PROPS_DIR, MAT_DIR, TEX_UE_DIR):
        if not E.does_directory_exist(d):
            E.make_directory(d)

    hg_bc  = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_Hourglass_BC.png",  "T_Cook_Hourglass_BC",  "BC")
    hg_n   = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_Hourglass_N.png",   "T_Cook_Hourglass_N",   "N")
    hg_orm = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_Hourglass_ORM.png", "T_Cook_Hourglass_ORM", "ORM")

    m_hg = base_imp.build_pbr_atlas_material("M_CookingHourglass_PBR", hg_bc, hg_n, hg_orm, dynamic_cook=False)
    m_glass = E.load_asset(f"{MAT_DIR}/M_CookingGlass_PBR")
    if not m_glass:
        raise RuntimeError("Missing existing M_CookingGlass_PBR")

    mat_lib = {
        "CookHourglass": m_hg,
        "BlownGlass": m_glass,
    }

    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    results = []
    for name, spec in man["assets"].items():
        results.append(base_imp.import_one_mesh(PROPS_DIR, name, spec["lods"], spec["colliders"], mat_lib, spec.get("slots")))

    RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_OUT.write_text(json.dumps({
        "imported": results,
        "materials": [f"{MAT_DIR}/M_CookingHourglass_PBR", f"{MAT_DIR}/M_CookingGlass_PBR"],
        "textures": [
            f"{TEX_UE_DIR}/T_Cook_Hourglass_BC",
            f"{TEX_UE_DIR}/T_Cook_Hourglass_N",
            f"{TEX_UE_DIR}/T_Cook_Hourglass_ORM",
        ],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"UE_HOURGLASS_IMPORT_DONE: count={len(results)}")


if __name__ == "__main__":
    main()
