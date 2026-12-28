"""Step 0c: Immutable SHA-256 pre-edit backup + one-click rollback script for DesertEagleSovereignPyre_20261227."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
OUT_BEFORE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleSovereignPyre_20261227\Before")
OUT_BEFORE.mkdir(parents=True, exist_ok=True)

FILES_TO_BACKUP = [
    "Content/ColdSteelData/gunsmith.json",
    "Content/ColdSteelData/items.json",
    "Config/DefaultGame.ini",
    "Source/FPSGAME/Weapons/DesertEagleAssets.h",
    "Source/FPSGAME/Weapons/GunsmithModificationTier.h",
    "Source/FPSGAME/Weapons/PistolDualEquipment.cpp",
    "Source/FPSGAME/Weapons/PistolDualWieldCombat.cpp",
    "Source/FPSGAME/Weapons/WeaponOwnershipPreloadSubsystem.cpp",
    "Source/FPSGAME/Weapons/RedLaserSeats.inl",
    "Source/FPSGAME/FPSGAMECharacter.h",
    "Source/FPSGAME/FPSGAMECharacterInitialization.cpp",
    "Source/FPSGAME/FPSGAMECharacterProfile.cpp",
    "Source/FPSGAME/FPSGAMECharacterFiring.cpp",
    "Source/FPSGAME/FPSGAMECharacterInput.cpp",
    "Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp",
    "Source/FPSGAME/Characters/FPSPlayerBodyGunEffects.cpp",
    "Source/FPSGAME/Multiplayer/ColdSteelPlayerState.h",
    "Source/FPSGAME/Multiplayer/ColdSteelPlayerHitValidation.cpp",
    "Source/FPSGAME/Multiplayer/ColdSteelPlayerHitSettlement.cpp",
    "Source/FPSGAME/Skills/ColdSteelSkillTypes.h",
    "Source/FPSGAME/Skills/ColdSteelSkillCombat.cpp",
    "Source/FPSGAME/Skills/ColdSteelSkillModel.cpp",
    "Source/FPSGAME/UI/ArtisanRefitAnchors.cpp",
    "Source/FPSGAME/UI/ColdSteelIconResources.cpp",
    "Source/FPSGAME/UI/ColdSteelQuickSlot.cpp",
    "Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp",
    "Source/FPSGAME/UI/ColdSteelPickupWeapon.cpp",
    "Source/FPSGAME/UI/M4StandalonePreview.cpp",
    "Source/FPSGAME/UI/StatusEffectsComponent.cpp",
    "Source/FPSGAME/UI/M4GunsmithLayout.cpp",
]

entries = []
ps_lines = [
    "$ErrorActionPreference = 'Stop'",
    f"$BackupRoot = '{OUT_BEFORE}'",
    f"$ProjectRoot = '{ROOT}'",
]
for rel in FILES_TO_BACKUP:
    src = ROOT / rel
    if not src.is_file():
        print(f"SKIP_MISSING {rel}")
        continue
    dst = OUT_BEFORE / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    entries.append({"rel": rel, "size": src.stat().st_size, "sha256": sha})
    ps_lines.append(f"Copy-Item -Force (Join-Path $BackupRoot '{rel}') (Join-Path $ProjectRoot '{rel}')")

manifest = {
    "task": "DesertEagleSovereignPyre_20261227",
    "created_at": datetime.now().isoformat(),
    "count": len(entries),
    "files": entries,
}
(OUT_BEFORE / "backup_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
(OUT_BEFORE / "restore_before.ps1").write_text("\n".join(ps_lines) + "\n", encoding="utf-8")
print(f"BACKUP_OK count={len(entries)} dir={OUT_BEFORE}")
