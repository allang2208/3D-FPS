"""Read package hard references in an offline UE Python commandlet, using recorded game-entry roots."""
import json
import os
from collections import defaultdict
from pathlib import Path

def read_registry(roots):
    import unreal

    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.search_all_assets(True)
    options = unreal.AssetRegistryDependencyOptions(
        include_hard_package_references=True,
        include_soft_package_references=False,
        include_game_package_references=True,
        include_editor_only_package_references=False,
        include_searchable_names=False,
        include_soft_management_references=False,
        include_hard_management_references=False,
    )
    # Preserve shared parents and cycles. Each package is queried exactly once.
    edges = {}
    missing = []
    pending = [p.split(".", 1)[0] for p in roots]
    while pending:
        package = pending.pop()
        if package in edges:
            continue
        if package.startswith("/Script/"):
            edges[package] = []
            continue
        if not registry.get_assets_by_package_name(package):
            edges[package] = []
            missing.append(package)
            continue
        dependencies = registry.get_dependencies(package, options)
        if dependencies is None:
            missing.append(package)
        children = sorted({str(d) for d in (dependencies or [])})
        edges[package] = children
        pending.extend(child for child in children if child not in edges)
    return edges, missing


def inventory(summary, saved_graph=None):
    roots = defaultdict(set)
    sync = defaultdict(list)
    compiler_waits = defaultdict(list)
    for trip in summary:
        for obj, consumers in trip["resources"].items():
            roots[obj].update(consumers)
        for pkg, observed in trip["sync_packages"].items():
            sync[pkg].append(dict(trip=trip["trip"], **observed))
        for pkg, notice in trip.get("engine_asset_wait_notices", {}).items():
            compiler_waits[pkg].append(dict(trip=trip["trip"], **notice))
    if saved_graph is None:
        edges, missing = read_registry(roots)
    else:
        edges, missing = saved_graph["packages"], saved_graph["unavailable"]
        unknown = {obj.split(".", 1)[0] for obj in roots}.difference(edges)
        if unknown:
            raise ValueError("Recorded roots absent from registry snapshot: " + ", ".join(sorted(unknown)))
    if not roots or not any(edges.values()):
        raise ValueError("No usable hard-dependency graph. Use an editor commandlet with -ForceDependsGathering.")

    rows = []
    for obj, consumers in sorted(roots.items()):
        package = obj.split(".", 1)[0]
        reachable = {package}
        queue = [package]
        while queue:
            for child in edges.get(queue.pop(), []):
                if child not in reachable:
                    reachable.add(child)
                    queue.append(child)
        rows.append({
            "object": obj,
            "first_introducing_groups": sorted(consumers),
            "package": package,
            "direct_hard_packages": edges[package],
            "transitive_package_count_including_script": len(reachable) - 1,
            "sync_requests_for_root": sync.get(package, []),
            "engine_asset_wait_notices_for_root": compiler_waits.get(package, []),
            "observed_sync_packages_in_closure": sorted(reachable.intersection(sync)),
        })
    return {
        "reference_kind": "Runtime hard package dependencies, editor-only edges excluded; /Script modules are terminal.",
        "sync_scope": "Game-thread process-level sync requests observed during the recorded window. An overlap does not identify the requesting caller or bytes read.",
        "roots": rows,
        "hard_edges": dict(sorted(edges.items())),
        "missing_registry_packages": sorted(missing),
    }


summary = Path(os.environ["FPS_HILLS_ENTRY_SUMMARY"])
output = Path(os.environ["FPS_HILLS_ENTRY_DEPENDENCIES"])
snapshot = os.environ.get("FPS_HILLS_ENTRY_REGISTRY_SNAPSHOT")
graph = json.loads(Path(snapshot).read_text(encoding="utf-8-sig")) if snapshot else None
data = inventory(json.loads(summary.read_text(encoding="utf-8-sig")), graph)
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print("HILLS_ENTRY_REGISTRY roots=%d packages=%d" % (len(data["roots"]), len(data["hard_edges"])), flush=True)
