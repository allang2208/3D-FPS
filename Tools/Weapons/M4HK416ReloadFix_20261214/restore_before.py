"""Restore all 40 original .uasset files from immutable Before/ snapshot and verify SHA-256."""
import hashlib, json, shutil
from pathlib import Path

MANIFEST = Path(r"F:\FPSGAMEData\ArtProduction\M4HK416ReloadFix_20261214\Before\manifest.json")
m = json.loads(MANIFEST.read_text(encoding="utf-8"))

def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()

restored = 0
for asset_path, info in m.items():
    bak = Path(info["backup"])
    dst = Path(info["src"])
    exp = info["sha256_before"]
    if sha256(bak) != exp:
        raise RuntimeError(f"Backup corrupted: {bak}")
    shutil.copy2(bak, dst)
    if sha256(dst) != exp:
        raise RuntimeError(f"Restore verify failed: {dst}")
    restored += 1

print(f"RESTORED_AND_VERIFIED={restored}/{len(m)} SHA256_OK")
