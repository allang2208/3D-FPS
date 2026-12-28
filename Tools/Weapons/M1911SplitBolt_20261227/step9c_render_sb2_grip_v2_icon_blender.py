r"""Step 9c (M1911SplitBolt_20261227 — SB2 Forged Carbon Grip V2):
Render crisp 3/4 studio hero icon of SB2 Forged-Carbon Grip V2 in Blender 5.1 Cycles
showcasing the 100% uniform 3.00 mm chopped forged-carbon bezel, deep CNC isolation trench,
55-deg truncated micro-diamond pyramids + 9 beveled diagonal channels, mag-release C-scallop,
and twin solid 3D countersunk blued-titanium / gunmetal Torx T15 grip screws!
"""
import sys
from pathlib import Path

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
import step4a_render_icons_blender as ic

PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\GripV2_20261228")
RAW_DIR   = PROD_ROOT / "IconsRaw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
ic.RAW_DIR = RAW_DIR

GROUPS = [
    {
        "name": "M1911_SB2_GripV2",
        "frame_key": "m1911",
        "lp_bin": PROD_ROOT / "SM_M1911_SB2_GripSurface_V2_LowPoly.bin",
        # Shooter's LEFT (+e_side) side showcases the uniform 3.00mm forged-carbon bezel, C-scallop, 9 beveled channels & twin Torx screws!
        "side_sign": +1.0, "azim_deg": 20.0, "elev_deg": 10.0, "dist_mm": 255.0, "roll_deg": -18.0,
        "patterns": [
            ("ue_m1911_reargrip_m1911_sb2_grip", PROD_ROOT / "Textures_4K", "M1911_SB2_GripV2"),
        ],
    },
]

if __name__ == "__main__":
    ic.render_pistol_icons(GROUPS)
    print("STEP9C_SB2_GRIP_V2_ICON_RAW_OK", flush=True)
