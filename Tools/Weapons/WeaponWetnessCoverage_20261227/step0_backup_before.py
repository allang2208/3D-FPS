"""Step 0: Immutable SHA-256 Backup & One-Click Restore Script for WeaponWetnessCoverage_20261227."""
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
CONTENT = ROOT / "Content"
TARGETS_JSON = Path(r"C:\Users\allan\.gemini\antigravity\brain\86b9e50a-9d76-49fc-ae14-3520e5e4b496\scratch\wetness_targets_curated.json")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\WeaponWetnessCoverage_20261227")
BEFORE_DIR = PROD_DIR / "Before"
BEFORE_DIR.mkdir(parents=True, exist_ok=True)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


targets = json.loads(TARGETS_JSON.read_text(encoding="utf-8"))
files = [CONTENT / "ColdSteelData" / "gunsmith.json"]
for t in targets:
    pkg = t["package"]
    assert pkg.startswith("/Game/"), pkg
    rel = pkg[len("/Game/"):].replace("/", "\\") + ".uasset"
    fp = CONTENT / rel
    if fp.is_file():
        files.append(fp)

# Preserve unique order
seen = set()
unique_files = []
for fp in files:
    k = str(fp).lower()
    if k not in seen:
        seen.add(k)
        unique_files.append(fp)

manifest = []
ps_lines = [
    "# Auto-generated one-click rollback for WeaponWetnessCoverage_20261227",
    "$ErrorActionPreference = 'Stop'",
]

for fp in unique_files:
    rel = fp.relative_to(ROOT)
    dst = BEFORE_DIR / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(fp, dst)
    h = sha256(dst)
    manifest.append({
        "src": str(fp),
        "backup": str(dst),
        "rel": str(rel).replace("\\", "/"),
        "size": dst.stat().st_size,
        "sha256": h,
    })
    ps_lines.append(f"Copy-Item -LiteralPath '{dst}' -Destination '{fp}' -Force")

(BEFORE_DIR / "backup_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
(BEFORE_DIR / "restore_before.ps1").write_text("\n".join(ps_lines) + "\n", encoding="utf-8")
# Also copy curated target list into PROD_DIR for provenance
shutil.copy2(TARGETS_JSON, PROD_DIR / "wetness_targets_curated.json")
print(f"BACKUP_COMPLETE files={len(manifest)} dir={BEFORE_DIR}")
