"""Keep the equipped model and the framed inventory image on the same release."""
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
RELEASE = DATA / "ArtProduction/AKMBlackFalcon/R4_Release"
ICONS = ART / "R4/Icon"
RECIPE = PROJECT / "SourceAssets/AKM/BlackFalconR1/Icon/build_icon.py"
BLENDER = Path("E:/Program Files/Blender Foundation/Blender 5.1/blender.exe")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def apply():
    current = json.loads((RELEASE / "published.json").read_text("utf-8-sig"))
    mesh = CONTENT / "Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior.uasset"
    if digest(mesh) != current["sha256"]:
        raise RuntimeError("The installed model differs from the R4 release.")
    final_art = json.loads((ART / "R4/Body/mesh.json").read_text("utf-8-sig"))
    source = ART / "R4/Body" / final_art["glb"]
    fingerprint = digest(source)
    if fingerprint != final_art["sha256"]["glb"]:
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
    backup = RELEASE / "Before/Icon" / official.name
    backup.parent.mkdir(parents=True, exist_ok=True)
    if not backup.exists():
        prior = ART / "R3/Icon/BlackFalcon_IconSource.png"
        proof = ICONS / "R3-framing-check.png"
        recipe["frame"](prior, proof)
        if digest(proof) != digest(official):
            raise RuntimeError("Current icon differs from the archived R3 art.")
        shutil.copy2(official, backup)
        proof.unlink()
    recorded = RELEASE / "icon.json"
    prior_r4 = json.loads(recorded.read_text("utf8")) if recorded.exists() else {}
    if digest(official) not in (digest(backup), digest(framed), prior_r4.get("icon_sha256")):
        raise RuntimeError("Icon has changed since the R4 backup.")
    if digest(official) != digest(framed):
        pending = official.with_suffix(".R4-pending.png")
        shutil.copy2(framed, pending)
        pending.replace(official)
    report = {"icon": str(official), "master": str(master), "model_sha256": fingerprint,
              "icon_sha256": digest(official), "previous_icon": str(backup),
              "previous_sha256": digest(backup)}
    pending = recorded.with_suffix(".pending.json")
    pending.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    pending.replace(recorded)


if __name__ == "__main__":
    apply()
