"""Atomically archive old unqualified metal ingot icons to F:/FPSGAMEData/trash/ with SHA-256 restore manifest,
deploy unified top-down 768x384 AgX PNG icons to Content/ColdSteelData/Icons/, and update items.json."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

SRC_ICONS = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/IngotIcons20261220/Icons")
CONTENT_DATA = Path(r"F:/FPSGAMEData/Content/ColdSteelData")
CONTENT_ICONS = CONTENT_DATA / "Icons"
TRASH_DIR = Path(r"F:/FPSGAMEData/trash/OreVeinUpgrade20261204/IngotIconsUnify_20261220")
RECEIPT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/IngotIconsUnify_20261220")
RECEIPT_PATH = RECEIPT_DIR / "published.json"

DEPLOY_IDS = ["ironIngot", "copperIngot", "silverIngot", "platinumIngot", "goldIngot", "steelIngot"]
REPLACE_EXISTING = [CONTENT_ICONS / f"{i}.png" for i in ("ironIngot", "copperIngot", "silverIngot", "goldIngot")]
CULL_LEGACY = [
    CONTENT_ICONS / "CraftingMaterialTiers20261026/platinumIngot.png",
    CONTENT_ICONS / "CraftingMaterialTiers20261026/platinumIngot.uasset",
    CONTENT_ICONS / "CraftingMaterialTiers20261026/steelIngot.png",
    CONTENT_ICONS / "CraftingMaterialTiers20261026/steelIngot.uasset",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_ue_closed():
    out = subprocess.check_output(
        ["powershell", "-NoProfile", "-Command", "(Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue).Count"],
        text=True,
    ).strip()
    if out and out != "0":
        raise RuntimeError(f"UnrealEditor is running (count={out}); close it before modifying Content.")


def archive_file(src: Path, rel_bucket: str, remove_src: bool) -> dict | None:
    if not src.exists():
        return None
    dst = TRASH_DIR / rel_bucket / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    h = sha256_file(src)
    size = src.stat().st_size
    if remove_src:
        shutil.move(str(src), str(dst))
    else:
        shutil.copy2(str(src), str(dst))
    assert sha256_file(dst) == h, f"SHA-256 mismatch archiving {src}"
    return {
        "original_path": str(src),
        "trash_path": str(dst),
        "sha256": h,
        "bytes": size,
        "action": "moved_to_trash" if remove_src else "backed_up_before_replace",
    }


def main():
    ensure_ue_closed()
    TRASH_DIR.mkdir(parents=True, exist_ok=True)
    RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

    # Pre-verify all 6 source PNGs exist
    for def_id in DEPLOY_IDS:
        sp = SRC_ICONS / f"{def_id}.png"
        if not sp.exists():
            raise FileNotFoundError(f"Missing unified icon source: {sp}")

    manifest = {
        "batch": "IngotIconsUnify_20261220",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "trash_root": str(TRASH_DIR),
        "archived_and_culled": [],
        "deployed": [],
        "items_json_changes": [],
    }

    # 1. Backup replaced icons (iron/copper/silver/gold)
    for p in REPLACE_EXISTING:
        rec = archive_file(p, "ReplacedIcons", remove_src=False)
        if rec:
            manifest["archived_and_culled"].append(rec)

    # 2. Move/cull old unqualified platinumIngot & steelIngot PNG + unused UASSET
    for p in CULL_LEGACY:
        rec = archive_file(p, "CulledLegacyCraftingMaterialTiers20261026", remove_src=True)
        if rec:
            manifest["archived_and_culled"].append(rec)

    # 3. Backup items.json before editing
    items_path = CONTENT_DATA / "items.json"
    rec = archive_file(items_path, "ConfigBackup", remove_src=False)
    if rec:
        manifest["archived_and_culled"].append(rec)

    # 4. Deploy all 6 unified 768x384 PNGs to Content/ColdSteelData/Icons/
    for def_id in DEPLOY_IDS:
        sp = SRC_ICONS / f"{def_id}.png"
        dp = CONTENT_ICONS / f"{def_id}.png"
        shutil.copy2(str(sp), str(dp))
        h = sha256_file(dp)
        manifest["deployed"].append({
            "id": def_id,
            "source_path": str(sp),
            "target_path": str(dp),
            "sha256": h,
            "bytes": dp.stat().st_size,
        })

    # 5. Update items.json safely via exact targeted replacement (preserving formatting/ordering)
    raw = items_path.read_text(encoding="utf-8")
    replacements = [
        ('"icon": "Icons/CraftingMaterialTiers20261026/steelIngot.png"', '"icon": "Icons/steelIngot.png"'),
        ('"ue_icon": "Icons/CraftingMaterialTiers20261026/steelIngot.png"', '"ue_icon": "Icons/steelIngot.png"'),
        ('"icon": "Icons/CraftingMaterialTiers20261026/platinumIngot.png"', '"icon": "Icons/platinumIngot.png"'),
        ('"ue_icon": "Icons/CraftingMaterialTiers20261026/platinumIngot.png"', '"ue_icon": "Icons/platinumIngot.png"'),
    ]
    for old_s, new_s in replacements:
        cnt = raw.count(old_s)
        if cnt != 1:
            raise RuntimeError(f"Expected 1 occurrence of {old_s} in items.json, found {cnt}")
        raw = raw.replace(old_s, new_s, 1)
        manifest["items_json_changes"].append({"from": old_s, "to": new_s})

    # Validate JSON parses cleanly before writing
    parsed = json.loads(raw)
    for def_id in DEPLOY_IDS + ["magicCrystalIngot"]:
        ue_ic = parsed[def_id].get("ue_icon")
        expected = f"Icons/{def_id}.png"
        if ue_ic != expected:
            raise RuntimeError(f"items.json {def_id}.ue_icon mismatch: got {ue_ic}, expected {expected}")
        if not (CONTENT_DATA / ue_ic).exists():
            raise RuntimeError(f"Deployed icon missing on disk: {CONTENT_DATA / ue_ic}")

    items_path.write_text(raw, encoding="utf-8")
    manifest["items_json_after_sha256"] = sha256_file(items_path)

    RECEIPT_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[PUBLISH-OK] Deployed {len(manifest['deployed'])} icons, archived/culled {len(manifest['archived_and_culled'])} files.")
    print(f"[RECEIPT] {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
