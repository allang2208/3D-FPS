"""Create isolated UE 5.8 authoring Stage for EastBridge-R1 at F:/FPSGAMEData/ArtProduction/HillsForestPath/EastBridge-R1/Stage.

Writable copied subtrees (formal D:/FPS3D/FPSGAME/Content untouched!):
  - Content/GameMaps/ (L_ForestPathVillage.umap writable)
  - Content/ForestPathStudy/VillageRegion/{CliffExposure, Ecology, Reference, Themes, RiverLake, WoodlandDressing, RiverBridge(new)}
Read-only NTFS junctions for all other Content, Binaries, Config, Plugins, Shaders, Source, DerivedDataCache.
"""
import shutil
import subprocess
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
STAGE = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/EastBridge-R1/Stage")


def make_junction(link: Path, target: Path):
    if link.exists() or link.is_symlink():
        return
    link.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True, text=True, check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"mklink /J failed: {link} -> {target}: {res.stdout} {res.stderr}")


def main():
    STAGE.mkdir(parents=True, exist_ok=True)
    for d in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
        make_junction(STAGE / d, PROJECT / d)
    for d in ("Intermediate", "Saved"):
        (STAGE / d).mkdir(exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")

    sc = STAGE / "Content"
    pc = PROJECT / "Content"
    sc.mkdir(exist_ok=True)

    # Top-level Content dirs: junction everything except GameMaps and ForestPathStudy
    for entry in pc.iterdir():
        if entry.name in ("GameMaps", "ForestPathStudy"):
            continue
        dst = sc / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # GameMaps: copy L_ForestPathVillage.umap writable, junction subdirs
    gm_s, gm_p = sc / "GameMaps", pc / "GameMaps"
    gm_s.mkdir(exist_ok=True)
    for entry in gm_p.iterdir():
        dst = gm_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        else:
            if not dst.exists() or entry.name == "L_ForestPathVillage.umap":
                shutil.copy2(entry, dst)

    # ForestPathStudy: junction everything except VillageRegion
    fps_s, fps_p = sc / "ForestPathStudy", pc / "ForestPathStudy"
    fps_s.mkdir(exist_ok=True)
    for entry in fps_p.iterdir():
        if entry.name == "VillageRegion":
            continue
        dst = fps_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # VillageRegion: copy writable subdirs (including RiverLake & WoodlandDressing/Leaves!), junction all read-only subdirs!
    vr_s, vr_p = fps_s / "VillageRegion", fps_p / "VillageRegion"
    vr_s.mkdir(exist_ok=True)
    writable_dirs = {"CliffExposure", "Ecology", "Reference", "Themes", "RiverLake", "WoodlandDressing"}
    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.is_dir():
            if entry.name in writable_dirs:
                if not dst.exists():
                    shutil.copytree(entry, dst)
            else:
                make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # Create fresh RiverBridge writable folder
    (vr_s / "RiverBridge").mkdir(exist_ok=True)
    print(f"EAST_BRIDGE_STAGE_READY: {STAGE}")


if __name__ == "__main__":
    main()
