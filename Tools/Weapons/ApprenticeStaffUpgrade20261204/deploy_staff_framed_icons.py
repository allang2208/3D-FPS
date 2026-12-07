"""Atomic Backup, Grip Icon Archive, 27 PNG Deployment, Isolated-Host UE 5.8 Texture2D Import & Publish.

Strictly follows FPSGAME WORKFLOW.md §4.1, editor-open-development.md, and attachment-icons.md:
  - Blocks immediately if interactive UnrealEditor.exe is running
  - Backs up all pre-existing staff mod icons (PNG + uasset) with SHA-256 manifest before touching anything
  - Archives the 7 orphaned retired grip_lining icon files to F:/FPSGAMEData/trash/ApprenticeStaffRemoveGrip20261205/
    with recovery manifest stored outside trash
  - Deploys all 27 1024x1024 pure-grayscale StandardEmptyFrame PNGs to Content/ColdSteelData/AttachmentIcons20260913/
  - Imports all 44 UE Texture2D twins (27 AttachmentIcons20260913 + 17 Weapons/ApprenticeStaff20260927/Icons/T_<opt>)
    in isolated Host (-NullRHI) and atomically copies them to production F:/FPSGAMEData/Content/
  - Hard-verifies T_ApprenticeStaff.uasset & equipment-bar PNGs remain 100% untouched (identical SHA-256!)
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD_CONTENT = Path(r"F:\FPSGAMEData\Content")
ATTACH_DIR = PROD_CONTENT / "ColdSteelData" / "AttachmentIcons20260913"
STAFF_ICONS_DIR = PROD_CONTENT / "Weapons" / "ApprenticeStaff20260927" / "Icons"
EQUIP_ICON_DIR = PROD_CONTENT / "ColdSteelData" / "Icons"

MANIFEST_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffFramedIcons20261205\deploy_manifest.json")
BATCH_OUT = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\FramedIcons20261205")
BEFORE_DIR = BATCH_OUT / "Before"
TRASH_GRIP_DIR = Path(r"F:\FPSGAMEData\trash\ApprenticeStaffRemoveGrip20261205\AttachmentIcons20260913")

HOST_UPROJECT = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\Upgrade20261204\Host\StaffUpgradeHost.uproject")
HOST_CONTENT = HOST_UPROJECT.parent / "Content"
UE_CMD = Path(r"E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe")
IMPORT_SCRIPT = ROOT / "Tools" / "Weapons" / "ApprenticeStaffUpgrade20261204" / "import_staff_framed_icons_ue.py"

ORPHAN_GRIP_FILES = [
    "ue_apprentice_staff_category_grip_lining.png",
    "ue_apprentice_staff_category_grip_lining.uasset",
    "ue_apprentice_staff_grip_lining_false.png",
    "ue_apprentice_staff_grip_lining_false.uasset",
    "ue_apprentice_staff_grip_lining_alloy_grip.png",
    "ue_apprentice_staff_grip_lining_pine_grip.png",
    "ue_apprentice_staff_grip_lining_sandalwood_grip.png",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def check_no_unreal_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "$p = Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue; if ($p) { ($p | ForEach-Object { $_.Id }) -join ',' }"],
        capture_output=True, text=True, check=False,
    )
    pids = res.stdout.strip()
    if pids:
        raise RuntimeError(f"BLOCKED: Interactive UnrealEditor.exe is running (PID={pids}). Close UE Editor first!")


def check_exclusive_unlock(paths: list[Path]):
    for p in paths:
        if not p.exists():
            continue
        try:
            with p.open("r+b"):
                pass
        except OSError as exc:
            raise RuntimeError(f"LOCKED TARGET FILE: {p} ({exc})") from exc


def main():
    check_no_unreal_editor()
    BATCH_OUT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    bindings = manifest["bindings"]
    if len(bindings) != 27:
        raise RuntimeError(f"Expected 27 bindings, got {len(bindings)}")

    # Snapshot protected equipment-bar icons BEFORE doing anything!
    protected = {
        "T_ApprenticeStaff.uasset": STAFF_ICONS_DIR / "T_ApprenticeStaff.uasset",
        "ue_apprentice_staff.png": EQUIP_ICON_DIR / "ue_apprentice_staff.png",
        "apprentice_staff.png": EQUIP_ICON_DIR / "apprentice_staff.png",
    }
    protected_before = {k: sha256_file(v) for k, v in protected.items()}

    # 1. Idempotent Before-backup with SHA-256 manifest
    before_manifest_path = BATCH_OUT / "before_backup_manifest.json"
    if not before_manifest_path.exists():
        (BEFORE_DIR / "AttachmentIcons20260913").mkdir(parents=True, exist_ok=True)
        (BEFORE_DIR / "StaffIcons").mkdir(parents=True, exist_ok=True)
        backed = []
        for f in sorted(ATTACH_DIR.glob("ue_apprentice_staff*")):
            if f.is_file():
                dst = BEFORE_DIR / "AttachmentIcons20260913" / f.name
                shutil.copy2(f, dst)
                backed.append({"orig": str(f), "backup": str(dst), "size": f.stat().st_size, "sha256": sha256_file(dst)})
        for entry in bindings:
            sname = entry.get("staff_icon_uasset")
            if sname:
                f = STAFF_ICONS_DIR / f"{sname}.uasset"
                if f.is_file():
                    dst = BEFORE_DIR / "StaffIcons" / f.name
                    shutil.copy2(f, dst)
                    backed.append({"orig": str(f), "backup": str(dst), "size": f.stat().st_size, "sha256": sha256_file(dst)})
        before_manifest_path.write_text(json.dumps({
            "batch": manifest["batch"],
            "backed_up_at": datetime.now(timezone.utc).isoformat(),
            "count": len(backed),
            "files": backed,
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"BACKUP_BEFORE_OK count={len(backed)}", flush=True)
    else:
        print("BACKUP_BEFORE_PRESERVED (already exists)", flush=True)

    # 2. Archive orphaned grip_lining icons to trash (with recovery manifest outside trash!)
    TRASH_GRIP_DIR.mkdir(parents=True, exist_ok=True)
    grip_manifest_path = BATCH_OUT / "retired_grip_icons_manifest.json"
    archived = []
    for fname in ORPHAN_GRIP_FILES:
        src = ATTACH_DIR / fname
        dst = TRASH_GRIP_DIR / fname
        if src.is_file():
            check_exclusive_unlock([src])
            shutil.move(str(src), str(dst))
            archived.append({"original": str(src), "archived_to": str(dst), "size": dst.stat().st_size, "sha256": sha256_file(dst)})
        elif dst.is_file():
            archived.append({"original": str(src), "archived_to": str(dst), "size": dst.stat().st_size, "sha256": sha256_file(dst)})
    grip_manifest_path.write_text(json.dumps({
        "batch": "ApprenticeStaffRemoveGrip20261205_AttachmentIcons",
        "archived_at": datetime.now(timezone.utc).isoformat(),
        "count": len(archived),
        "files": archived,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ARCHIVED_GRIP_ICONS count={len(archived)}", flush=True)

    # 3. Pre-check locks & deploy all 27 1024x1024 RGBA PNGs to Content/ColdSteelData/AttachmentIcons20260913/
    png_targets = [ATTACH_DIR / f"{e['runtime_key']}.png" for e in bindings]
    check_exclusive_unlock(png_targets)
    png_records = []
    for entry in bindings:
        src = Path(entry["master_png"])
        dst = ATTACH_DIR / f"{entry['runtime_key']}.png"
        shutil.copy2(src, dst)
        png_records.append({
            "runtime_key": entry["runtime_key"],
            "dest_png": str(dst),
            "size": dst.stat().st_size,
            "sha256": sha256_file(dst),
        })
    (BATCH_OUT / "deploy_png_receipt.json").write_text(json.dumps({
        "batch": manifest["batch"],
        "deployed_at": datetime.now(timezone.utc).isoformat(),
        "count": len(png_records),
        "files": png_records,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"DEPLOYED_PNGS count={len(png_records)}", flush=True)

    # 4. Run UE 5.8 -NullRHI in isolated Host to import all 44 Texture2D .uasset twins
    ue_log = BATCH_OUT / "ue_import_framed_icons.log"
    cmd = [
        str(UE_CMD),
        str(HOST_UPROJECT),
        f"-ExecutePythonScript={IMPORT_SCRIPT}",
        "-NullRHI",
        "-unattended",
        "-nop4",
        "-nosplash",
        "-nosound",
        "-NoLiveCoding",
        "-AssetGatherAll=false",
        "-NoAssetRegistryCacheWrite",
        "-DDC=InstalledNoZenLocalFallback",
        "-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache",
        f"-abslog={ue_log}",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    print(f"UE_HOST_IMPORT_EXIT={proc.returncode}", flush=True)
    if proc.returncode != 0:
        raise RuntimeError(f"UE isolated Host import failed (exit={proc.returncode}); check {ue_log}")

    # 5. Atomic copy all 44 .uasset twins from Host -> Production F:/FPSGAMEData/Content/
    pairs: list[tuple[Path, Path, str]] = []
    for entry in bindings:
        rk = entry["runtime_key"]
        src_u = HOST_CONTENT / "ColdSteelData" / "AttachmentIcons20260913" / f"{rk}.uasset"
        dst_u = ATTACH_DIR / f"{rk}.uasset"
        pairs.append((src_u, dst_u, f"ColdSteelData/AttachmentIcons20260913/{rk}.uasset"))
        sname = entry.get("staff_icon_uasset")
        if sname:
            src_s = HOST_CONTENT / "Weapons" / "ApprenticeStaff20260927" / "Icons" / f"{sname}.uasset"
            dst_s = STAFF_ICONS_DIR / f"{sname}.uasset"
            pairs.append((src_s, dst_s, f"Weapons/ApprenticeStaff20260927/Icons/{sname}.uasset"))

    for src_u, _, _ in pairs:
        if not src_u.is_file():
            raise RuntimeError(f"Missing Host-imported .uasset: {src_u}")
    check_exclusive_unlock([dst_u for _, dst_u, _ in pairs])

    uasset_records = []
    for src_u, dst_u, rel in pairs:
        dst_u.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_u, dst_u)
        uasset_records.append({
            "relative_path": rel,
            "size": dst_u.stat().st_size,
            "sha256": sha256_file(dst_u),
        })

    # 6. Post-publish verification assertions!
    for k, v in protected.items():
        after_hash = sha256_file(v)
        if after_hash != protected_before[k]:
            raise RuntimeError(f"CRITICAL: Protected equipment-bar icon {k} changed! before={protected_before[k]} after={after_hash}")

    remaining_grip = [f.name for f in ATTACH_DIR.glob("ue_apprentice_staff*grip*")]
    if remaining_grip:
        raise RuntimeError(f"Orphaned grip icon files still present: {remaining_grip}")

    active_pngs = sorted(ATTACH_DIR.glob("ue_apprentice_staff_*.png"))
    active_uassets = sorted(ATTACH_DIR.glob("ue_apprentice_staff_*.uasset"))
    if len(active_pngs) != 27 or len(active_uassets) != 27:
        raise RuntimeError(f"Unexpected AttachmentIcons20260913 counts: png={len(active_pngs)} uasset={len(active_uassets)}")

    (BATCH_OUT / "publish_uassets_receipt.json").write_text(json.dumps({
        "batch": manifest["batch"],
        "published_at": datetime.now(timezone.utc).isoformat(),
        "total_uassets": len(uasset_records),
        "active_attachment_pngs": len(active_pngs),
        "active_attachment_uassets": len(active_uassets),
        "grip_files_remaining": 0,
        "protected_equip_icons_untouched": True,
        "files": uasset_records,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PUBLISH_FRAMED_ICONS_OK pngs=27 uassets={len(uasset_records)} grip_left=0 equip_icons_untouched=True", flush=True)


if __name__ == "__main__":
    main()
