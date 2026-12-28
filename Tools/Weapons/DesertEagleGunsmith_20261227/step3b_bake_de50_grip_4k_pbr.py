r"""Step 3B — 4K Embree 4 10-Map PBR Baker for Desert Eagle Bespoke Conformal Grip Surface!

Bakes real 3D HighPoly -> LowPoly Embree 4 geometric base (Normal, 20-sample Cosine-Hemisphere AO,
Curvature, Height16, MaterialID) + synthesizes 3 bespoke ACES-calibrated 4K PBR sets:
  - DE50_Grip_Granular_V2
  - DE50_Grip_Diamond_V2
  - DE50_Grip_QuickDot_V2

Outputs 10 archive 4K PNGs per set on F: ArtProduction + UV0 proof PNG on F: ArtReviews.
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
GRIP_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
sys.path.insert(0, str(GRIP_TOOLS))

import step3_bake_13sets_4k_pbr as baker

MODEL_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleGunsmith_20261227\Model_R1\GripSurface")
REV_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\DesertEagleGunsmith_20261227")
REV_DIR.mkdir(parents=True, exist_ok=True)

# Redirect baker review outputs cleanly to DesertEagleGunsmith_20261227
baker.REV_DIR = REV_DIR

stats = json.loads((MODEL_DIR / "de50_grip_cad_stats.json").read_text(encoding="utf-8"))
px_per_mm = float(stats["px_per_mm"])
print(f"Baking Desert Eagle GripSurface 4K PBR @ {px_per_mm:.2f} px/mm...", flush=True)

base = baker.bake_geometry_base(
    "DE50_Grip",
    [("DE50", MODEL_DIR / "de50_hp.bin", MODEL_DIR / "de50_lp.bin", px_per_mm)],
    ao_dist=5.0,
    seed=261227,
)

report = {}
# Use the ACES-calibrated deep obsidian/graphite palette ("pv2011" — matches Desert Eagle's heavy dark graphite frame!)
for pat, pitch_mm, suf, seed in [
    ("granular", 0.30, "Granular", 511),
    ("diamond",  1.30, "Diamond",  512),
    ("quickdot", 1.05, "QuickDot", 513),
]:
    pref = f"DE50_Grip_{suf}_V2"
    report[pref] = baker.synthesize_and_save_set(
        "pv2011",
        pat,
        pref,
        base,
        MODEL_DIR / "Textures" / suf,
        pitch_mm,
        seed,
    )

rep_path = MODEL_DIR / "de50_pbr_bake_report.json"
rep_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(f"STEP3B_DE50_4K_PBR_OK -> {rep_path}", flush=True)
