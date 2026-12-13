"""Install HorseWalkR60 biomechanically verified lateral walk into A_Warhorse_Walk ONLY."""
import json
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from install_horse_gaits_r47 import install_clip


def main():
    batch = Path(os.environ.get("HORSE_WALK_R60_DIR", r"F:\FPSGAMEData\ArtProduction\HillsVillageStable\HorseWalkR60-20261213"))
    receipt = dict(
        Walk=install_clip("Walk", "A_Warhorse_Walk", batch / "lateral_walk_r60.json.gz", "StableWalkFit"),
    )
    out = batch / "ue_install_receipt.json"
    out.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    ue.log("HORSE_WALK_R60_INSTALLED " + json.dumps(receipt))


if __name__ == "__main__":
    main()
