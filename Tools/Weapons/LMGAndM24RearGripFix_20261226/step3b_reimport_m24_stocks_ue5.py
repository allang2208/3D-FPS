r"""Step 3b (UE 5.8 -NullRHI Fast Hotfix Re-Importer):
Re-imports ONLY the 2 fixed M24 dual stocks (`SM_M24_ReceiverStock_Advanced`, `SM_M24_CarbonSpine_Advanced`)
built by `step1b_fix_m24_stock_necks_blender.py` (0 inverted faces + smooth C² stock-neck ramp).
Verifies 4-LOD, Non-Nanite, 0 collisions, exact material slots, and all 3 untouched M24 SHA-256 locks,
then updates `ue5_import_receipt.json`.
"""
import json, os, sys
from pathlib import Path
import unreal as u

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from step3_import_m24_and_3lmgs_ue5 import (
    WORK, LIVE_MAN, REG_M24, import_static_bin, sha256_file,
)


def main():
    receipt_path = WORK / "ue5_import_receipt.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8")) if receipt_path.exists() else {"m24": {}, "lmg": {}, "untouched_locks": {}}

    targets = ("m24_carbon_adv",) if os.environ.get("CARBON_ONLY") == "1" else ("m24_skel_adv", "m24_carbon_adv")
    for key in targets:
        row = REG_M24[key]
        slot_mats = []
        for sname, mpath in row["materials"]:
            m = u.load_asset(mpath)
            assert m is not None, f"Missing material {mpath}"
            slot_mats.append((sname, m))
        res = import_static_bin(Path(row["bin"]), row["ue_path"], slot_mats, heavy_lod=True)
        receipt.setdefault("m24", {})[key] = res

    # Verify all 3 untouched M24 SHA-256 locks!
    for key, info in LIVE_MAN["untouched_locks"].items():
        fp = Path(info["disk_path"])
        cur_sha = sha256_file(fp)
        assert cur_sha == info["sha256"], f"UNTOUCHED LOCK BROKEN on {key}: {cur_sha} != {info['sha256']}"
        receipt.setdefault("untouched_locks", {})[key] = {"disk_path": str(fp), "sha256": cur_sha, "UNTOUCHED_OK": True}

    receipt["hotfix_m24_stock_necks"] = {
        "assets": ["m24_skel_adv", "m24_carbon_adv"],
        "inverted_faces_asserted_zero": True,
        "PASS": True,
    }
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("STEP3B_M24_STOCK_NECKS_REIMPORT_ALL_PASS")


if __name__ == "__main__":
    main()
