r"""Step 3A — Render 3 Upgraded M1911 Grip V3 Hero Icons (Granular / Diamond / QuickDot) in Blender 5.1 Cycles!
Renders from the Left (-s) side at a crisp 3/4 oblique angle showcasing the exact 1911 factory contour,
mag-release thumb scallop, layered G10 CNC bevel, and twin 3D brushed titanium Torx T15 grip screws!
"""
import json, math, struct, sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector, Matrix

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
from cad_grip_core import REF_DIR, GripFrame
import step4a_render_icons_blender as ic

ROOT_PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911GripUpgradeV3_20261227")
MODEL_DIR = ROOT_PROD / "Model_V3"
RAW_DIR   = MODEL_DIR / "IconsRaw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
ic.RAW_DIR = RAW_DIR

GROUPS = [
    {
        "name": "M1911_Grip_V3",
        "frame_key": "m1911",
        "lp_bin": MODEL_DIR / "M1911_GripSurface_V3_LowPoly.bin",
        # Shooter's LEFT (+e_side) side showcases the iconic 1911 mag-release thumb scallop + full factory arch + twin Torx screws!
        "side_sign": +1.0, "azim_deg": 20.0, "elev_deg": 10.0, "dist_mm": 255.0, "roll_deg": -18.0,
        "patterns": [
            ("ue_m1911_reargrip_pistol_grip_granular", MODEL_DIR / "Textures/Granular", "M1911_Grip_Granular_V3"),
            ("ue_m1911_reargrip_pistol_grip_diamond",  MODEL_DIR / "Textures/Diamond",  "M1911_Grip_Diamond_V3"),
            ("ue_m1911_reargrip_pistol_grip_quickdot", MODEL_DIR / "Textures/QuickDot", "M1911_Grip_QuickDot_V3"),
        ],
    },
]

if __name__ == "__main__":
    ic.render_pistol_icons(GROUPS)
    print("STEP3A_M1911_GRIP_V3_ICONS_RAW_OK", flush=True)
