"""Backup prior Storm Core uassets & atomically publish all 5 Storm Core V5 (Option A) .uasset files."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HOST_CONTENT = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\Upgrade20261204\Host\Content")
PROD_CONTENT = Path(r"F:\FPSGAMEData\Content")
WORK_DIR = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\HeadRedesign20261206")
RECEIPT_IN = WORK_DIR / "host_import_v5_storm_receipt.json"
BEFORE_DIR = WORK_DIR / "BeforeV5Storm"
BEFORE_MANIFEST = WORK_DIR / "before_v5_storm_backup_manifest.json"
PUBLISH_RECEIPT = WORK_DIR / "publish_storm_v5_receipt.json"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ue_pkg_to_rel(pkg: str) -> Path:
    if not pkg.startswith("/Game/"):
        raise ValueError(f"Expected /Game/ package, got {pkg}")
    return Path(pkg[len("/Game/"):] + ".uasset")


def ensure_ue_closed():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "$p = Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue; if ($p) { ($p | ForEach-Object { $_.Id }) -join ',' }"],
        capture_output=True, text=True, check=False,
    )
    out = res.stdout.strip()
    if out:
        raise RuntimeError(f"UnrealEditor.exe is running (PIDs: {out}); refuse to publish while Editor holds locks!")


def main():
    ensure_ue_closed()
    if not RECEIPT_IN.is_file():
        raise FileNotFoundError(f"Missing Storm V5 host receipt: {RECEIPT_IN}")
    receipt = json.loads(RECEIPT_IN.read_text(encoding="utf-8"))
    saved_pkgs = list(receipt.get("saved_uassets") or [])
    if not saved_pkgs:
        raise RuntimeError("Empty saved_uassets in Storm V5 host receipt")

    pairs = []
    for pkg in saved_pkgs:
        rel = ue_pkg_to_rel(pkg)
        src = HOST_CONTENT / rel
        dst = PROD_CONTENT / rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing staged Host Storm V5 uasset: {src}")
        pairs.append((pkg, src, dst))

    if not BEFORE_MANIFEST.is_file():
        BEFORE_DIR.mkdir(parents=True, exist_ok=True)
        backed = []
        for pkg, _, dst in pairs:
            if dst.is_file():
                rel = ue_pkg_to_rel(pkg)
                bkp = BEFORE_DIR / rel
                bkp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bkp)
                backed.append({
                    "package": pkg,
                    "prod_path": str(dst),
                    "backup_path": str(bkp),
                    "size": dst.stat().st_size,
                    "sha256": sha256_file(dst),
                })
        BEFORE_MANIFEST.write_text(
            json.dumps({"created_utc": datetime.now(timezone.utc).isoformat(), "backed_up_count": len(backed), "files": backed}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"BACKUP_V5_STORM_CREATED count={len(backed)}", flush=True)
    else:
        print(f"BACKUP_V5_STORM_PRESERVED manifest={BEFORE_MANIFEST}", flush=True)

    published = []
    for pkg, src, dst in pairs:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        published.append({
            "package": pkg,
            "src": str(src),
            "dst": str(dst),
            "size": dst.stat().st_size,
            "sha256": sha256_file(dst),
        })

    PUBLISH_RECEIPT.write_text(
        json.dumps({"published_utc": datetime.now(timezone.utc).isoformat(), "batch": "ApprenticeStaffStormCoreV5_OptionA_20261206", "count": len(published), "files": published}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"STORM_V5_PUBLISHED count={len(published)} receipt={PUBLISH_RECEIPT}", flush=True)


if __name__ == "__main__":
    main()
