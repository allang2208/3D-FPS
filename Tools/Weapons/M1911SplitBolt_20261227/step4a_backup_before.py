"""Step 4a: Create SHA-256 pre-modification backup + restore_before.ps1 for all existing D-drive files
touched by M1911SplitBolt_20261227 Game R3 integration.
"""
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(r"d:\FPS3D\FPSGAME")
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Before")
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

TARGETS = [
    "Config/DefaultGame.ini",
    "Content/ColdSteelData/gunsmith.json",
    "Content/ColdSteelData/items.json",
    "Source/FPSGAME/FPSGAMECharacterProfile.cpp",
    "Source/FPSGAME/FPSGAMECharacterViewmodel.cpp",
    "Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp",
    "Source/FPSGAME/Development/WeaponRailSources.cpp",
    "Source/FPSGAME/UI/ArtisanRefitAnchors.cpp",
    "Source/FPSGAME/UI/ColdSteelIconResources.cpp",
    "Source/FPSGAME/UI/ColdSteelPickupWeapon.cpp",
    "Source/FPSGAME/UI/ColdSteelWeaponIconCatalogCommandlet.cpp",
    "Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp",
    "Source/FPSGAME/UI/M4GunsmithLayout.cpp",
    "Source/FPSGAME/UI/M4StandalonePreview.cpp",
    "Source/FPSGAME/Weapons/GunsmithModificationTier.h",
    "Source/FPSGAME/Weapons/M1911AttachmentVisual.cpp",
    "Source/FPSGAME/Weapons/M1911WeaponAssets.h",
    "Source/FPSGAME/Weapons/M4GunsmithVisual.cpp",
    "Source/FPSGAME/Weapons/PhantomRearGripVisual.cpp",
    "Source/FPSGAME/Weapons/PistolDualEquipment.cpp",
    "Source/FPSGAME/Weapons/RedLaserSeats.inl",
    "Source/FPSGAME/Weapons/WeaponOwnershipPreloadSubsystem.cpp",
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


manifest = {"project": "M1911SplitBolt_20261227", "files": []}
restore_lines = [
    "$ErrorActionPreference = 'Stop'",
    f"$BackupRoot = '{BACKUP_DIR}'",
    f"$ProjRoot   = '{ROOT}'",
]
for rel in TARGETS:
    src = ROOT / rel
    assert src.is_file(), f"Missing target file: {src}"
    dst = BACKUP_DIR / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(src, dst)
    manifest["files"].append({"rel": rel, "bytes": src.stat().st_size, "sha256": sha256(src)})
    restore_lines.append(f"Copy-Item -Force (Join-Path $BackupRoot '{rel}') (Join-Path $ProjRoot '{rel}')")

restore_lines.append("Write-Host 'M1911SplitBolt_20261227 Before files restored.'")
(BACKUP_DIR / "backup_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
(BACKUP_DIR / "restore_before.ps1").write_text("\n".join(restore_lines) + "\n", encoding="utf-8")
print(f"BACKUP_OK count={len(manifest['files'])} dir={BACKUP_DIR}")
