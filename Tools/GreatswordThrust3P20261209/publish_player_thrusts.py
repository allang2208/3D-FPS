"""Publish the 12 owned greatsword thrust 3P clip keys in Content/ColdSteelData/player_body.json
strictly through `Tools/PlayerBody/config_transaction.py` (atomic field-level diff preserving
all other parallel edits, formatting, and BOM!).

Owned keys (6 per body x 2 bodies = 12 keys):
  Jason (`clips`):
    - Melee.FullBody.HighlandRidgeThrust
    - Melee.FullBody.HighlandRidgeThrust.Standard
    - Melee.FullBody.HighlandRidgeThrust.LongGrip
    - Melee.FullBody.Thrust
    - Melee.FullBody.Thrust.Standard
    - Melee.FullBody.Thrust.LongGrip
  Kaitlin (`body_variants.kaitlin.clips`):
    - Melee.FullBody.HighlandRidgeThrust
    - Melee.FullBody.HighlandRidgeThrust.Standard
    - Melee.FullBody.HighlandRidgeThrust.LongGrip
    - Melee.FullBody.Thrust
    - Melee.FullBody.Thrust.Standard
    - Melee.FullBody.Thrust.LongGrip
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\GreatswordThrust3P20261209\V1_20261209")
BAKE_RECEIPT = PROD_DIR / "ue5_bake_receipt.json"
PUB_RECEIPT = PROD_DIR / "published_config_receipt.json"

sys.path.insert(0, str(PROJECT_ROOT / "Tools" / "PlayerBody"))
from config_transaction import commit  # noqa: E402


def main():
    if not BAKE_RECEIPT.exists():
        raise RuntimeError(f"Missing UE5 bake receipt: {BAKE_RECEIPT}")
    baked = json.loads(BAKE_RECEIPT.read_text(encoding="utf-8"))
    assets = baked["assets_by_key"]

    cfg_path = PROJECT_ROOT / "Content" / "ColdSteelData" / "player_body.json"
    before = cfg_path.read_bytes()
    cfg = json.loads(before.decode("utf-8-sig"))

    owned_paths: list[tuple[str, ...]] = []
    previous_values: dict[str, str | None] = {}
    new_values: dict[str, str] = {}

    role_map = {
        "RidgeThrust": "Melee.FullBody.HighlandRidgeThrust",
        "ComboThrust": "Melee.FullBody.Thrust",
    }

    for kind, prefix in (("Jason", ()), ("Kaitlin", ("body_variants", "kaitlin"))):
        body_node = cfg if not prefix else cfg["body_variants"]["kaitlin"]
        clips = body_node["clips"]
        for role, base_key in role_map.items():
            for suffix, grip in (("", "Standard"), (".Standard", "Standard"), (".LongGrip", "LongGrip")):
                key = base_key + suffix
                target = assets[kind][grip][role]
                path_tuple = prefix + ("clips", key)
                label = "/".join(path_tuple)
                previous_values[label] = clips.get(key)
                clips[key] = target
                new_values[label] = target
                owned_paths.append(path_tuple)

    receipt = commit(
        cfg_path,
        before,
        cfg,
        owned_paths=owned_paths,
        producer=str(Path(__file__).resolve()),
    )

    out = {
        "feature": "GreatswordThrust3P20261209",
        "status": receipt["status"],
        "transaction_receipt": receipt,
        "owned_count": len(owned_paths),
        "previous_values": previous_values,
        "new_values": new_values,
        "git_commit": None,
        "git_push": None,
    }
    PUB_RECEIPT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[PUBLISHED] {len(owned_paths)} clip keys updated via config_transaction ({receipt['status']}) -> {PUB_RECEIPT}")


if __name__ == "__main__":
    main()
