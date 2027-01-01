"""Read-only UE Python commandlet. No imports, saves, cooking or package loads."""
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "Tools/Build"))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__, writes=False)

import unreal

folder = ROOT / "Work/QACookScope" / os.environ["FPS_QA_SCOPE_BATCH"]
folder.resolve().relative_to((ROOT / "Work/QACookScope").resolve())
out = folder / "registry.json"
registry = unreal.AssetRegistryHelpers.get_asset_registry()
registry.search_all_assets(True)
registry.wait_for_completion()
options = unreal.AssetRegistryDependencyOptions(
    include_soft_package_references=True, include_hard_package_references=True,
    include_searchable_names=False, include_soft_management_references=True,
    include_hard_management_references=True)
classes = {}
for asset in registry.get_all_assets():
    name = str(asset.package_name)
    if not name.startswith(("/Script/", "/Engine/", "/Temp/", "/Memory/")):
        classes[name] = str(asset.asset_class_path.asset_name)
print("QA_SCOPE querying hard, soft and management dependencies", len(classes))
graph = {}
for pkg in sorted(classes):
    deps = registry.get_dependencies(unreal.Name(pkg), options) or []
    graph[pkg] = [classes[pkg], sorted({str(x) for x in deps if not str(x).startswith(("/Script/", "/Engine/"))})]
with out.open("x", encoding="utf-8") as stream:
    json.dump(dict(batch=os.environ["FPSGAME_QUEUE_BATCH"], snapshot=time.time(), packages=graph),
              stream, ensure_ascii=False, separators=(",", ":"))
print("QA_SCOPE complete", len(graph), out)
