"""Targeted Headless UE 5.8 Importer for SteleCantor V4.2 60 Hz Unified Fluid & Anti-Pop Pounce/Spray Upgrade.
Updates the changed production assets under /Game/Monsters/SteleCantor/:
  1. /Game/Monsters/SteleCantor/Animations/A_SC_Pounce_Windup           (V4 zero-pop 55f @ 60fps)
  2. /Game/Monsters/SteleCantor/Animations/A_SC_Pounce_Flight           (V4 zero-pop 43f @ 60fps)
  3. /Game/Monsters/SteleCantor/Animations/A_SC_Pounce_Backstep         (V4 zero-pop 73f @ 60fps)
  4. /Game/Monsters/SteleCantor/Animations/A_SC_Attack_AbyssSpraySweep  (V2 zero-pop 211f @ 60fps)
  5. /Game/Monsters/SteleCantor/Materials/M_SC_AbyssFluid               (V4 velocity-streak Beer-Lambert HLSL)
  6. /Game/Monsters/SteleCantor/Water/DA_SC_AbyssFlow                   (60 Hz Slot 0 V4.2 PinSpray + Slot 1 V4.2 WideSpray, 0 frozen frames!)
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
import unreal as u

chk = subprocess.run(["tasklist.exe", "/FI", "IMAGENAME eq UnrealEditor.exe", "/NH"], capture_output=True)
if b"unrealeditor.exe" in chk.stdout.lower():
    raise RuntimeError("Interactive UnrealEditor.exe is running! Defer live package writes.")

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\SteleCantor")
import import_stelecantor_ue5 as imp

SRC_ROOT   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223")
FLUID_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\FluidVFX_V1")
DEST_ROOT  = "/Game/Monsters/SteleCantor"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

# 1) Rebuild M_SC_AbyssFluid from upgraded SteleCantor_AbyssFluid.ush
fluid_mat = imp.build_approved_abyss_fluid_material()

# 2) Re-import updated zero-pop Pounce & WideSpray FBXs onto existing SK_SteleCantor_Skeleton
sk_mesh = u.load_asset(f"{DEST_ROOT}/SK_SteleCantor")
if not sk_mesh:
    raise RuntimeError("Missing SK_SteleCantor!")
skeleton = sk_mesh.get_editor_property("skeleton")

anim_names = [
    "A_SC_Pounce_Windup",
    "A_SC_Pounce_Flight",
    "A_SC_Pounce_Backstep",
    "A_SC_Attack_AbyssSpraySweep",
]
imported_anims = {}
for name in anim_names:
    anim = imp.import_file(
        SRC_ROOT / "Animations" / f"{name}.fbx",
        "Animations",
        imp.fbx_options(False, skeleton=skeleton),
    )
    imp.save_asset(anim)
    imported_anims[name] = {
        "asset": anim.get_path_name(),
        "duration_s": round(float(anim.get_play_length()), 4),
    }

# 3) Package unified 60 Hz constant-topology SC_AbyssFlow_DNW2.bin (Slot 0 V4.2 PinSpray + Slot 1 V4.2 WideSpray) -> DA_SC_AbyssFlow
dnw2_bin = FLUID_ROOT / "SC_AbyssFlow_DNW2.bin"
water_da = u.SteleCantorLord.prepare_stele_cantor_water(str(dnw2_bin))
if not water_da:
    raise RuntimeError(f"PrepareSteleCantorWater failed for {dnw2_bin}")
imp.save_asset(water_da)

# Save receipt
r_path = SRC_ROOT / "Receipts" / "ue5_v42_60hz_fluid_import_receipt.json"
r_path.write_text(json.dumps({
    "animations": imported_anims,
    "material": fluid_mat.get_path_name(),
    "water_data_asset": water_da.get_path_name(),
    "dnw2_source": str(dnw2_bin),
    "dnw2_kb": dnw2_bin.stat().st_size // 1024,
    "sample_rate_hz": 60,
    "slots": ["Slot 0: PouncePinSpray V4.2 (217f @ 60Hz)", "Slot 1: WideSpraySweep V4.2 (211f @ 60Hz)"],
    "runtime_tested": False,
}, indent=2), encoding="utf-8")
print(f"[STELECANTOR V4.2 60Hz POUNCE+WIDE UE IMPORT COMPLETE] -> {r_path}", flush=True)
