"""Replay only the two documented 2026-12-23 M24 optic upgrades on the 10/28 rail fit.
The historical source materials and scope sockets remain evidence, not new-model inputs."""
from pathlib import Path
import json
import re

root = Path(__file__).resolve().parent
recipe = json.loads((root / "SourceAssets/M24CommonOptics20261028/fit_recipe.json").read_text(encoding="utf8"))
header = root / "Source/FPSGAME/Weapons/M24OpticCoordinates.h"
code = header.read_text(encoding="utf8")
edits = json.loads((root / "upgrades.json").read_text(encoding="utf8"))
published = {}
for key, original in recipe["assets"].items():
    if "source_translation_cm" not in original:
        continue
    xyz = original["source_translation_cm"].copy()
    eye = original["ocular_forward_delta_cm"]
    if key in edits:
        change = edits[key]
        if xyz != change["expected_xyz_cm"] or round(eye, 7) != change["expected_eye_cm"]:
            raise ValueError("Unexpected historical seat: " + key)
        old = ",".join(f"{v:.7f}f" for v in xyz)
        xyz = [0, change["signed_y_cm"], recipe["rail_source_cm"][1][2]]
        new = ",".join(f"{v:.7f}f" for v in xyz)
        target = f'if(Key==TEXT("{key}"))Position=FVector({old});'
        if code.count(target) != 1:
            raise ValueError(target)
        code = code.replace(target, target.replace(old, new))
        before = f'if(Key==TEXT("{key}"))return {eye:.7f}f;'
        if code.count(before) != 1:
            raise ValueError(before)
        eye = change["eye_cm"]
        code = code.replace(before, f'if(Key==TEXT("{key}"))return {eye:.7f}f;')
    published[key] = dict(xyz_cm=xyz, ocular_forward_cm=round(eye, 7), yaw=-90)
if len(published) != 7 or not set(edits) <= published.keys():
    raise ValueError("M24 optic families changed")
# Only a fresh staged header is written, never Source in the project.
(root / "M24OpticCoordinates.current.h").write_text(code, encoding="utf8")
(root / "fit_current.json").write_text(json.dumps(published, indent=2), encoding="utf8")
