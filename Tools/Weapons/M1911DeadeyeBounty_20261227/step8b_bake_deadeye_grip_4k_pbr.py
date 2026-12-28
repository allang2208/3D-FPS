"""Step 8B: 4K Embree 4 PBR Baker for M1911 Deadeye Bounty Full-Contour Tactical Grip Surface.

Bakes isolated HighPoly -> LowPoly geometric base (Panel @ 31.07 px/mm + 4x 3D Gold Torx Screws @ 71.9 px/mm)
with 20-sample cosine-hemisphere Embree 4 AO, tangent-space NormalDX, Curvature, Height16, MaterialID, and
synthesizes all 3 ACES-calibrated 4K PBR texture sets:
  - N9DE_Grip_Granular (deep matte silicon-carbide micro-stipple + blued-charcoal CNC frame + 18K brushed gold 3D Torx screws)
  - N9DE_Grip_Diamond  (razor-crisp 45-deg tactical pyramidal checkering + blued-charcoal CNC frame + 18K brushed gold 3D Torx screws)
  - N9DE_Grip_QuickDot (staggered hexagonal competition micro-dots + blued-charcoal CNC frame + 18K brushed gold 3D Torx screws)
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
GRIP_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
sys.path.insert(0, str(GRIP_TOOLS))

import step3_bake_13sets_4k_pbr as baker

MODEL_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\Model_R3\GripSurface")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeBounty_20261227\GripSurface")
REV_DIR.mkdir(parents=True, exist_ok=True)
baker.REV_DIR = REV_DIR

# Bespoke Deadeye Bounty ACES palette:
#   MatID=1: Deep tactical charcoal-obsidian elastomer / G10 grip field (matches Deadeye's royal-blue & gold contrast!)
#   MatID=2: Satin blued-charcoal CNC chamfered perimeter rail & thumb-scoop bevel (harmonizes with Deadeye's royal-blue frame!)
#   MatID=3: Deep matte shadow gutter & dark-anodized recessed 6-lobe Torx star socket
#   MatID=4: Brushed satin dark-titanium steel
#   MatID=5: Brushed 18K warm gold (exact match to Deadeye Bounty's mag release, slide stop, trigger & thumb safety!)
baker.PISTOL_PALETTES["deadeye"] = {
    1: [0.0068, 0.0072, 0.0084, 0.00, 0.80],
    2: [0.0155, 0.0190, 0.0300, 0.34, 0.38],
    3: [0.0014, 0.0016, 0.0022, 0.12, 0.90],
    4: [0.1200, 0.1280, 0.1420, 0.90, 0.28],
    5: [0.7350, 0.4680, 0.1220, 0.96, 0.20],
    6: [0.7500, 0.4900, 0.1350, 0.96, 0.20],
}

stats = json.loads((MODEL_DIR / "deadeye_grip_cad_stats.json").read_text(encoding="utf-8"))
px_panel = float(stats["px_per_mm_panel"])
px_screw = float(stats["px_per_mm_screw"])
print(f"Baking Deadeye GripSurface 4K PBR: Panel @ {px_panel:.2f} px/mm, 4x 3D Torx Screws @ {px_screw:.2f} px/mm...", flush=True)

base = baker.bake_geometry_base(
    "N9DE_Grip",
    [
        ("Panel",  MODEL_DIR / "deadeye_grip_panel_hp.bin",  MODEL_DIR / "deadeye_grip_panel_lp.bin",  px_panel),
        ("Screws", MODEL_DIR / "deadeye_grip_screws_hp.bin", MODEL_DIR / "deadeye_grip_screws_lp.bin", px_screw),
    ],
    ao_dist=4.5,
    seed=261227,
)

report = {}
for pat, pitch_mm, suf, seed in [
    ("granular", 0.34, "Granular", 701),
    ("diamond",  1.78, "Diamond",  702),
    ("quickdot", 1.42, "QuickDot", 703),
]:
    pref = f"N9DE_Grip_{suf}"
    report[pref] = baker.synthesize_and_save_set(
        "deadeye",
        pat,
        pref,
        base,
        MODEL_DIR / "Textures" / suf,
        pitch_mm,
        seed,
    )

rep_path = MODEL_DIR / "deadeye_grip_pbr_report.json"
rep_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(f"STEP8B_DEADEYE_GRIP_4K_PBR_OK -> {rep_path}", flush=True)
