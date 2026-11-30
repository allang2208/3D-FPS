"""Apply the dual-state Magic Supplies Shop (Plot 07) to L_AbandonedVillage.umap."""
import json
import os
from pathlib import Path
import shutil
import sys

import unreal as ue

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from install_magic_shop import install_magic_shop  # noqa: E402
from audit_magic_shop import run_audit  # noqa: E402

LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT = Path(os.environ["MAGICSHOP_LEVEL_RUN"])
SOURCE = ROOT / "SourceAssets/TemperateHillsVillage"
PACKAGE = ROOT / "Content" / (LEVEL.removeprefix("/Game/") + ".umap")

stamp = PACKAGE.stat().st_mtime_ns
shutil.copy2(PACKAGE, OUT / "Village.before.umap")

plan = json.loads((SOURCE / "layout.json").read_text(encoding="utf-8"))
kit = json.loads((SOURCE / "house-pieces.json").read_text(encoding="utf-8"))

world = ue.EditorLoadingAndSavingUtils.load_map(LEVEL)
if not world:
    raise RuntimeError("Could not load " + LEVEL)

actors = ue.get_editor_subsystem(ue.EditorActorSubsystem) or ue.new_object(ue.EditorActorSubsystem)
report = install_magic_shop(actors, plan, kit)
site = next(a for a in actors.get_all_level_actors() if "VillageMagicShop.Site" in map(str, a.tags))
audit = run_audit(actors, site)
report["audit"] = audit
if audit["status"] != "PASS":
    (OUT / "audit-failed.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    raise RuntimeError(f"MagicShop audit failed with {audit['error_count']} errors: {audit['errors'][:5]}")

if PACKAGE.stat().st_mtime_ns != stamp:
    raise RuntimeError("Village map changed on disk during authoring. Reload the latest package.")
if not ue.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
    raise RuntimeError("Failed to save " + LEVEL)

report["level"] = LEVEL
report["backup_umap"] = str(OUT / "Village.before.umap")
(OUT / "level-saved.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Saved {LEVEL} with Village_07_MagicShop (books={report['total_custom_books']}, staffs={report['modular_staffs_placed']}, windows={report['interactive_windows']})")
