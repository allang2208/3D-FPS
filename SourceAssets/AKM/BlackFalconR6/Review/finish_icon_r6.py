"""Regenerate the official FramedFirearms Gunsmith icon for Black Falcon R6 from the R6 GLB export."""
from __future__ import annotations

import hashlib
import json
import runpy
import shutil
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[4]
CONTENT = (PROJECT / "Content").resolve()
DATA = CONTENT.parent
ART = DATA / "ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
RELEASE = DATA / "ArtProduction/AKMBlackFalcon/R6_Release"
ICONS = ART / "R6/Icon"
RECIPE = PROJECT / "SourceAssets/AKM/BlackFalconR1/Icon/build_icon.py"
BLENDER = Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    source = ART / "R6/Body/SM_AKM_BlackFalcon_Exterior.glb"
    if not source.exists():
        raise FileNotFoundError(source)
    ICONS.mkdir(parents=True, exist_ok=True)
    master = ICONS / "BlackFalcon_R6_IconSource.png"
    with (ICONS / "render.log").open("wb") as log:
        subprocess.run(
            [str(BLENDER), "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1",
             "--python", str(RECIPE), "--", "--render", str(source), str(master)],
            check=True, stdout=log, stderr=subprocess.STDOUT,
        )
    recipe = runpy.run_path(str(RECIPE))
    framed = ICONS / "BlackFalcon_R6_Framed.png"
    recipe["frame"](master, framed)

    official = recipe["ICON"]
    backup = RELEASE / "Before/Icon" / official.name
    backup.parent.mkdir(parents=True, exist_ok=True)
    if not backup.exists() and official.exists():
        shutil.copy2(official, backup)

    pending = official.with_suffix(".R6-pending.png")
    shutil.copy2(framed, pending)
    pending.replace(official)

    report = {
        "icon": str(official),
        "master": str(master),
        "model_sha256": digest(source),
        "icon_sha256": digest(official),
        "backup": str(backup),
    }
    (RELEASE / "icon.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("AKM_R6_ICON_OK", json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
