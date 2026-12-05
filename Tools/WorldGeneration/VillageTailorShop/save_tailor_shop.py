"""Apply the dual-state Village Tailor Shop (Plot 08) to L_AbandonedVillage.umap with SHA-256 backup."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

import unreal as ue

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from install_tailor_shop import install_tailor_shop  # noqa: E402

LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT = Path(os.environ["TAILORSHOP_LEVEL_RUN"])
SOURCE = ROOT / "SourceAssets/TemperateHillsVillage"
PACKAGE = ROOT / "Content" / (LEVEL.removeprefix("/Game/") + ".umap")


def sha256_file(p: Path) -> str:
    with p.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


stamp = PACKAGE.stat().st_mtime_ns
before_sha = sha256_file(PACKAGE)
backup_path = OUT / "Before" / "L_AbandonedVillage.before.umap"
backup_path.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(PACKAGE, backup_path)

plan = json.loads((SOURCE / "layout.json").read_text(encoding="utf-8"))
kit = json.loads((SOURCE / "house-pieces.json").read_text(encoding="utf-8"))

world = ue.EditorLoadingAndSavingUtils.load_map(LEVEL)
if not world:
    raise RuntimeError("Could not load " + LEVEL)

actors = ue.get_editor_subsystem(ue.EditorActorSubsystem) or ue.new_object(ue.EditorActorSubsystem)
report = install_tailor_shop(actors, plan, kit)

if PACKAGE.stat().st_mtime_ns != stamp:
    raise RuntimeError("Village map changed on disk during authoring. Reload the latest package.")
if not ue.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
    raise RuntimeError("Failed to save " + LEVEL)

after_sha = sha256_file(PACKAGE)
report["level"] = LEVEL
report["before_sha256"] = before_sha
report["after_sha256"] = after_sha
report["backup_umap"] = str(backup_path)
(OUT / "level-saved.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(
    f"TAILORSHOP_LEVEL_SAVED site={report['site_label']} ruin={report['transferred_ruin_instances']} "
    f"windows={report['interactive_windows']} lights={report['interior_lights']} roles={report['roles']}"
)
