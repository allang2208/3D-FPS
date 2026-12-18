"""Step 8: Atomic, SHA-256-Verified Backup of the current Colab/HY-Motion Base-5 ChainWatcher
animation suite (UE .uassets + 60fps Master FBXs + anchor + UE import receipt) + 1-click rollback script.

Destination (WORKFLOW.md §4.1):
  F:/FPSGAMEData/ArtProduction/ChainWatcher/Backup_ColabBase5_20261216/
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

BACKUP_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\ChainWatcher\Backup_ColabBase5_20261216")
UE_ANIM_DIR = Path(r"F:\FPSGAMEData\Content\Monsters\ChainWatcher\Animations")
MASTERS_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\ColabMotion_20261216\Masters")
RECEIPT_SRC = Path(r"F:\FPSGAMEData\ArtProduction\ChainWatcher\ColabMotion_20261216\ue5_anims_import_receipt.json")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    if BACKUP_ROOT.exists():
        # Preserve original immutable backup if already taken; never overwrite an existing backup!
        manifest_existing = BACKUP_ROOT / "backup_manifest.json"
        if manifest_existing.exists():
            print(f"[SKIP] Immutable backup already exists: {manifest_existing}")
            return

    ue_dst = BACKUP_ROOT / "UE_Animations"
    fbx_dst = BACKUP_ROOT / "Masters_FBX"
    ue_dst.mkdir(parents=True, exist_ok=True)
    fbx_dst.mkdir(parents=True, exist_ok=True)

    entries = []

    def copy_record(src: Path, dst: Path, kind: str) -> None:
        if not src.exists():
            return
        shutil.copy2(str(src), str(dst))
        h_src = sha256_file(src)
        h_dst = sha256_file(dst)
        assert h_src == h_dst, f"Checksum mismatch copying {src} -> {dst}"
        entries.append({
            "kind": kind,
            "src": str(src),
            "backup": str(dst),
            "bytes": dst.stat().st_size,
            "sha256": h_dst,
        })

    for p in sorted(UE_ANIM_DIR.glob("A_ChainWatcher_*.uasset")):
        copy_record(p, ue_dst / p.name, "ue_uasset")

    for p in sorted(MASTERS_DIR.glob("*")):
        if p.is_file():
            copy_record(p, fbx_dst / p.name, "blender_master")

    if RECEIPT_SRC.exists():
        copy_record(RECEIPT_SRC, BACKUP_ROOT / RECEIPT_SRC.name, "ue_receipt")

    manifest = {
        "backup_id": "Backup_ColabBase5_20261216",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "description": "Pre-MotionBricks full state-machine rebuild backup (Colab HY-Motion base-5 + LanternWhip V1).",
        "file_count": len(entries),
        "total_bytes": sum(e["bytes"] for e in entries),
        "files": entries,
    }
    manifest_path = BACKUP_ROOT / "backup_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    rollback_script = BACKUP_ROOT / "rollback_to_colab_base5.py"
    rollback_script.write_text(
        '''"""One-click rollback to pre-MotionBricks Colab/HY-Motion base-5 ChainWatcher animation suite."""
from pathlib import Path
import json, shutil

ROOT = Path(__file__).resolve().parent
manifest = json.loads((ROOT / "backup_manifest.json").read_text(encoding="utf-8"))
for item in manifest["files"]:
    b = Path(item["backup"])
    s = Path(item["src"])
    s.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(b), str(s))
    print(f"[RESTORED] {b.name} -> {s}")
print(f"[ROLLBACK DONE] Restored {len(manifest['files'])} files.")
''',
        encoding="utf-8",
    )

    print(f"[BACKUP PASS] {len(entries)} files ({manifest['total_bytes']:,} bytes) -> {BACKUP_ROOT}")
    for e in entries:
        print(f"  - [{e['kind']}] {Path(e['backup']).name} ({e['bytes']:,} B, sha256={e['sha256'][:12]}...)")


if __name__ == "__main__":
    main()
