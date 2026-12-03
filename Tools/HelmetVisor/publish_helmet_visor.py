"""Safely wire first_person_overlay for all 3 closed helmets (Jason & Kaitlin) in player_body.json.

Backs up player_body.json before writing and verifies JSON structure & exact targets.
"""
import json
import shutil
from datetime import datetime
from pathlib import Path

PB_PATH = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/player_body.json")
BACKUP_DIR = Path(r"F:/FPSGAMEData/ArtProduction/HelmetVisor20261203/Before")
RECEIPT_PATH = Path(r"F:/FPSGAMEData/ArtProduction/HelmetVisor20261203/published.json")

OVERLAYS = {
    "ue_steel_armet": "/Game/Characters/ModularOutfit20260924/HelmetVisor20261203/MI_HelmetVisor_SteelArmet.MI_HelmetVisor_SteelArmet",
    "ue_knight_plate_helmet": "/Game/Characters/ModularOutfit20260924/HelmetVisor20261203/MI_HelmetVisor_KnightPlate.MI_HelmetVisor_KnightPlate",
    "ue_arcane_templar_helmet": "/Game/Characters/ModularOutfit20260924/HelmetVisor20261203/MI_HelmetVisor_ArcaneTemplar.MI_HelmetVisor_ArcaneTemplar",
}


def main():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_file = BACKUP_DIR / f"player_body.before_{stamp}.json"
    shutil.copy2(PB_PATH, backup_file)

    data = json.loads(PB_PATH.read_text(encoding="utf-8"))
    changes = []

    def apply_block(label, head_eq):
        for item_id, target_path in OVERLAYS.items():
            if item_id not in head_eq:
                raise KeyError(f"Missing {item_id} in {label}")
            old = head_eq[item_id].get("first_person_overlay")
            head_eq[item_id]["first_person_overlay"] = target_path
            changes.append({"scope": label, "item": item_id, "before": old, "after": target_path})

    apply_block("root (jason)", data["head_equipment"])
    for variant_name, variant in data.get("body_variants", {}).items():
        if isinstance(variant, dict) and "head_equipment" in variant:
            apply_block(f"body_variants.{variant_name}", variant["head_equipment"])

    PB_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Re-read and verify
    verify = json.loads(PB_PATH.read_text(encoding="utf-8"))
    for item_id, expected in OVERLAYS.items():
        assert verify["head_equipment"][item_id]["first_person_overlay"] == expected
        assert verify["body_variants"]["kaitlin"]["head_equipment"][item_id]["first_person_overlay"] == expected

    receipt = {
        "completed": True,
        "backup": str(backup_file),
        "target": str(PB_PATH),
        "changes": changes,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PLAYER_BODY_VISORS_PUBLISHED count={len(changes)} backup={backup_file}")


if __name__ == "__main__":
    main()
