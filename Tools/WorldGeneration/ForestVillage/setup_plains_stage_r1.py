"""Create isolated Stage project for Plains-R1 under F:/FPSGAMEData/ArtProduction/HillsForestPath/Plains-R1/Stage.

Hardlinks read-only Content assets from formal D:/FPS3D/FPSGAME/Content and makes real writable copies
of ONLY the packages Plains-R1 modifies (L_ForestPathVillage, Plains/, Themes/Hills/, Themes/Plains/,
Reference/Terrain/SM_ForestGround_*_07, Reference/ContinuousMeadow/T_ContinuousMeadowField).
"""
import os
import shutil
from pathlib import Path

FORMAL = Path("D:/FPS3D/FPSGAME")
STAGE = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/Plains-R1/Stage")

WRITABLE_PREFIXES = (
    "GameMaps/L_ForestPathVillage",
    "ForestPathStudy/VillageRegion/Plains",
    "ForestPathStudy/VillageRegion/Themes/PCG_HillsLandscape",
    "ForestPathStudy/VillageRegion/Themes/PCG_PlainsLandscape",
    "ForestPathStudy/VillageRegion/Themes/Hills",
    "ForestPathStudy/VillageRegion/Themes/Plains",
    "ForestPathStudy/VillageRegion/Ecology",
    "ForestPathStudy/VillageRegion/Reference/Terrain",
    "ForestPathStudy/VillageRegion/Reference/ContinuousMeadow/T_ContinuousMeadowField",
)


def is_writable(rel_posix: str) -> bool:
    for pref in WRITABLE_PREFIXES:
        if rel_posix == pref or rel_posix.startswith(pref + "/") or rel_posix.startswith(pref + "."):
            return True
    return False


def main():
    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.mkdir(parents=True, exist_ok=True)

    # Copy project descriptor & Config; junction Binaries & Plugins!
    shutil.copy2(FORMAL / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")
    shutil.copytree(FORMAL / "Config", STAGE / "Config")
    for jname in ("Binaries", "Plugins", "Shaders"):
        src = FORMAL / jname
        dst = STAGE / jname
        if src.exists():
            os.system(f'mklink /J "{dst}" "{src}" >NUL')

    src_content = FORMAL / "Content"
    dst_content = STAGE / "Content"
    dst_content.mkdir(parents=True, exist_ok=True)

    copied = 0
    linked = 0
    for root, dirs, files in os.walk(src_content):
        rel_dir = Path(root).relative_to(src_content)
        out_dir = dst_content / rel_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        for fn in files:
            src_f = Path(root) / fn
            dst_f = out_dir / fn
            rel_posix = (rel_dir / fn).as_posix()
            if is_writable(rel_posix):
                shutil.copy2(src_f, dst_f)
                copied += 1
            else:
                try:
                    os.link(src_f, dst_f)
                    linked += 1
                except OSError:
                    shutil.copy2(src_f, dst_f)
                    copied += 1

    print(f"STAGE_PLAINS_R1_READY: {STAGE} (linked={linked}, writable_copied={copied})")


if __name__ == "__main__":
    main()
