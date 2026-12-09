"""UE 5.8 Headless Importer — Hero 1P/3P Eating Spoon (SM_EatingSpoon).

Imports into /Game/Building/CookingWorkbench20261207/{Textures,Materials,Props} (already in DefaultGame.ini AlwaysCook):
  - 2K Linear-Light Calibrated PBR Atlas (NeverStream=False):
      * T_Cook_EatingSpoon_{BC,N,ORM}
  - Material:
      * M_CookingEatingSpoon_PBR (SM6 2K PBR walnut handle + antique brass ferrule + hammered pewter bowl)
  - 3-LOD Non-Nanite Static Mesh (KBoxElem + CTF_USE_SIMPLE_AND_COMPLEX):
      * SM_EatingSpoon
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

MANIFEST_PATH = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Export/eating_spoon_manifest.json")
TEX_SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/EatingSpoon")
RECEIPT_OUT = Path(r"F:/FPSGAMEData/ArtProduction/CookingWorkbench20261207/ue_import_eating_spoon_receipt.json")

PROPS_DIR = base_imp.PROPS_DIR
MAT_DIR = base_imp.MAT_DIR
TEX_UE_DIR = base_imp.TEX_UE_DIR

E = u.EditorAssetLibrary


def main():
    for d in (PROPS_DIR, MAT_DIR, TEX_UE_DIR):
        if not E.does_directory_exist(d):
            E.make_directory(d)

    sp_bc  = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_EatingSpoon_BC.png",  "T_Cook_EatingSpoon_BC",  "BC")
    sp_n   = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_EatingSpoon_N.png",   "T_Cook_EatingSpoon_N",   "N")
    sp_orm = base_imp.import_texture_2d(TEX_SRC_DIR / "T_Cook_EatingSpoon_ORM.png", "T_Cook_EatingSpoon_ORM", "ORM")

    m_sp = base_imp.build_pbr_atlas_material("M_CookingEatingSpoon_PBR", sp_bc, sp_n, sp_orm, dynamic_cook=False)
    mat_lib = {"CookEatingSpoon": m_sp}

    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    results = []
    for name, spec in man["assets"].items():
        results.append(base_imp.import_one_mesh(PROPS_DIR, name, spec["lods"], spec["colliders"], mat_lib, spec.get("slots")))

    RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_OUT.write_text(json.dumps({
        "imported": results,
        "materials": [f"{MAT_DIR}/M_CookingEatingSpoon_PBR"],
        "textures": [
            f"{TEX_UE_DIR}/T_Cook_EatingSpoon_BC",
            f"{TEX_UE_DIR}/T_Cook_EatingSpoon_N",
            f"{TEX_UE_DIR}/T_Cook_EatingSpoon_ORM",
        ],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"UE_EATING_SPOON_IMPORT_DONE: count={len(results)}")


if __name__ == "__main__":
    main()
