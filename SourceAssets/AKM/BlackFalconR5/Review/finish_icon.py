"""Refresh the framed inventory icon from the R5 export (same recipe as R1-R4)."""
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
RELEASE = DATA / "ArtProduction/AKMBlackFalcon/R5_Release"
ICONS = ART / "R5/Icon"
RECIPE = PROJECT / "SourceAssets/AKM/BlackFalconR1/Icon/build_icon.py"
BLENDER = Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def apply():
    current = json.loads((RELEASE / "published.json").read_text("utf-8-sig"))
    mesh = CONTENT / "Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior.uasset"
    if digest(mesh) != current["sha256"]:
        raise RuntimeError("The installed model differs from the R5 release.")
    art = json.loads((ART / "R5/Body/mesh.json").read_text("utf-8-sig"))
    source = ART / "R5/Body" / art["glb"]
    fingerprint = digest(source)
    if fingerprint != art["sha256"]["glb"]:
        raise RuntimeError("The icon model differs from the final art export.")
    ICONS.mkdir(parents=True, exist_ok=True)
    master = ICONS / "BlackFalcon_IconSource.png"
    stamp = ICONS / "input-sha256.txt"
    if not master.exists() or not stamp.exists() or stamp.read_text().strip().lower() != fingerprint:
        with (ICONS / "render.log").open("wb") as log:
            subprocess.run([BLENDER, "-b", "--factory-startup", "-t", "3", "--python-exit-code", "1",
                            "--python", RECIPE, "--", "--render", source, master],
                           check=True, stdout=log, stderr=subprocess.STDOUT)
        stamp.write_text(fingerprint, encoding="ascii")
    recipe = runpy.run_path(str(RECIPE))
    framed = ICONS / "BlackFalcon_Framed.png"
    recipe["frame"](master, framed)
    official = recipe["ICON"]
    r4 = json.loads((RELEASE.parent / "R4_Release/icon.json").read_text("utf-8-sig"))
    backup = RELEASE / "Before/Icon" / official.name
    backup.parent.mkdir(parents=True, exist_ok=True)
    if not backup.exists():
        if digest(official) != r4["icon_sha256"]:
            raise RuntimeError("Current icon differs from the R4 release icon.")
        shutil.copy2(official, backup)
    prior = json.loads((RELEASE / "icon.json").read_text("utf-8-sig")) if (RELEASE / "icon.json").exists() else {}
    if digest(official) not in (digest(backup), digest(framed), prior.get("icon_sha256")):
        raise RuntimeError("Icon has changed since the R5 backup.")
    if digest(official) != digest(framed):
        pending = official.with_suffix(".R5-pending.png")
        shutil.copy2(framed, pending)
        pending.replace(official)
    report = {"icon": str(official), "master": str(master), "model_sha256": fingerprint,
              "icon_sha256": digest(official), "previous_icon": str(backup), "previous_sha256": digest(backup)}
    out = RELEASE / "icon.json"
    tmp = out.with_suffix(".pending.json")
    tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    tmp.replace(out)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    apply()
