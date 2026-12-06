"""Fix duplicated 501k-vertex LOD1/LOD2 on SK_Jason_HighBootsFit_ue_leather_pants.

Preserves LOD0 100% untouched (501,211 verts) and regenerates LOD1 (50%) / LOD2 (20%)
via project-standard `FPSModularOutfitComponent.configure_outfit_lods` + `regenerate_lod`,
backing up the original `.uasset` with SHA-256 to F:/FPSGAMEData/ArtProduction/HillsVillageTavern/PerfOpt20261205_R2/Before/.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import shutil
from pathlib import Path

import unreal as u

PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
CONTENT_ROOT = PROJECT_ROOT / "Content"
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageTavern/PerfOpt20261205_R2")
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
RECEIPT_PATH = BATCH_DIR / "leather_pants_receipt.json"

PANTS_PKG = "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/ue_leather_pants/Jason_HighBootsFit/SK_Jason_HighBootsFit_ue_leather_pants"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def disk_files(pkg: str) -> list[Path]:
    stem = CONTENT_ROOT / pkg.split(".")[0][len("/Game/") :]
    return [Path(str(stem) + ext) for ext in (".uasset", ".uexp", ".ubulk", ".uptnl") if Path(str(stem) + ext).exists()]


def backup_pkg(pkg: str) -> list[dict]:
    out = []
    for src in disk_files(pkg):
        rel = src.relative_to(CONTENT_ROOT)
        dst = BEFORE_CONTENT / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        out.append(
            {
                "disk_path": str(src),
                "backup_path": str(dst),
                "before_size_bytes": dst.stat().st_size,
                "before_sha256": sha256_file(dst),
            }
        )
    return out


def main() -> None:
    lib = u.EditorAssetLibrary
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)

    backups = backup_pkg(PANTS_PKG)
    mesh = u.load_asset(PANTS_PKG)
    if not isinstance(mesh, u.SkeletalMesh):
        raise RuntimeError(f"Missing SkeletalMesh: {PANTS_PKG}")

    before_lods = [int(sk_sub.get_num_verts(mesh, i)) for i in range(int(sk_sub.get_lod_count(mesh)))]
    before_policy = mesh.get_editor_property("lod_settings")
    before_policy_path = before_policy.get_path_name() if before_policy else None

    mesh.modify()
    # Clear overriding 100%-copy LODSettings asset so ConfigureDistanceLODs (50%/20%) governs LOD1/LOD2 cleanly.
    if before_policy is not None:
        mesh.set_editor_property("lod_settings", None)
    if not u.FPSModularOutfitComponent.configure_outfit_lods(mesh):
        raise RuntimeError("FPSModularOutfitComponent.configure_outfit_lods returned False")
    if not sk_sub.regenerate_lod(mesh, 3, True, False):
        raise RuntimeError("SkeletalMeshEditorSubsystem.regenerate_lod returned False")
    if not lib.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Failed saving {PANTS_PKG}")

    after_lods = [int(sk_sub.get_num_verts(mesh, i)) for i in range(int(sk_sub.get_lod_count(mesh)))]
    if len(after_lods) < 3 or after_lods[0] != before_lods[0] or not (after_lods[2] < after_lods[1] < after_lods[0]):
        raise RuntimeError(f"Unexpected LOD verts before={before_lods} after={after_lods}")

    after_files = [
        {"disk_path": str(p), "after_size_bytes": p.stat().st_size, "after_sha256": sha256_file(p)}
        for p in disk_files(PANTS_PKG)
    ]

    receipt = {
        "batch": "PerfOpt20261205_R2_LeatherPantsLOD",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "package": PANTS_PKG,
        "before_lod_settings": before_policy_path,
        "after_lod_settings": None,
        "before_lod_verts": before_lods,
        "after_lod_verts": after_lods,
        "backups": backups,
        "after_files": after_files,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[PerfOpt20261205_R2] PANTS_LOD_OK before={before_lods} after={after_lods}")


if __name__ == "__main__":
    main()
