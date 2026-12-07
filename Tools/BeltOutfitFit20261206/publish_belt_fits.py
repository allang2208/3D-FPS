"""Field-level safe publisher for ALL 4 fitted belts into Content/ColdSteelData/modular_outfits.json.
Backs up pre-edit modular_outfits.json to F:/FPSGAMEData/ArtProduction/BeltOutfitFit20261206/Before/.
Preserves ALL other items, body variants, materials, stats, and unrelated fields untouched!
"""
import json
import shutil
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
MO_FP = ROOT / "Content/ColdSteelData/modular_outfits.json"
PROD = Path(r"F:\FPSGAMEData\ArtProduction\BeltOutfitFit20261206")
RECEIPT_FP = PROD / "ue_import_receipt.json"
BAK_DIR = PROD / "Before"
BAK_DIR.mkdir(parents=True, exist_ok=True)

bak_mo = BAK_DIR / "modular_outfits.json"
if not bak_mo.exists():
    shutil.copy2(MO_FP, bak_mo)

receipt = json.loads(RECEIPT_FP.read_text(encoding="utf-8"))
mo = json.loads(MO_FP.read_text(encoding="utf-8-sig"))

# Verify all 48 assets exist on disk before publishing
missing = []
for row in receipt["saved"]:
    pkg_rel = row["asset"].split(".")[0].removeprefix("/Game/") + ".uasset"
    if not (ROOT / "Content" / pkg_rel).is_file():
        missing.append(row["asset"])
if missing:
    raise RuntimeError(f"Missing saved UE belt assets ({len(missing)}): {missing[:5]}")

updated_routes = 0
for row in receipt["saved"]:
    bid = row["belt_id"]
    rig = row["body"]
    prof = row["profile"]
    shirt_id = row["shirt_id"]
    asset = row["asset"]
    qm = row.get("quiver_motion")

    items_map = mo["items"] if rig == "Jason" else mo["body_variants"]["kaitlin"]["items"]
    entry = items_map[bid]

    if prof == "default":
        entry["rig_meshes"][rig] = asset
        entry["owner_body_meshes"][rig] = asset
        entry["fit_reference"] = "unified_standard_pants_20261206"
        entry["source_revision"] = "BeltOutfitFit20261206"
        if qm is not None:
            entry["quiver_motion"] = qm
    else:
        sfm = entry.setdefault("shirt_fit_meshes", {})
        fit_obj = sfm.setdefault(shirt_id, {"rig_meshes": {}, "owner_body_meshes": {}})
        fit_obj["rig_meshes"][rig] = asset
        fit_obj["owner_body_meshes"][rig] = asset
        if qm is not None:
            fit_obj["quiver_motion"] = qm
    updated_routes += 1

MO_FP.write_text(json.dumps(mo, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
pub_rec = {
    "published": True,
    "modular_outfits_path": str(MO_FP),
    "backup_path": str(bak_mo),
    "updated_routes": updated_routes,
    "belts": sorted({r["belt_id"] for r in receipt["saved"]}),
    "profiles": sorted({r["profile"] for r in receipt["saved"]}),
}
(PROD / "published.json").write_text(json.dumps(pub_rec, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"PUBLISHED_BELT_FITS_OK: routes={updated_routes} belts={len(pub_rec['belts'])} profiles={len(pub_rec['profiles'])}")
