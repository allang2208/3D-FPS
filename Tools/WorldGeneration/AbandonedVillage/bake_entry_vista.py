"""Author the lightweight entry manifest from the saved village and its exterior LOD recipe."""
import json
import math
import os
from pathlib import Path

import unreal as u


PACKAGE = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"


def pose(transform):
    p, q, s = transform.translation, transform.rotation, transform.scale3d
    return [p.x, p.y, p.z, q.x, q.y, q.z, q.w, s.x, s.y, s.z]


def matches(component, expected, actor):
    mesh = component.static_mesh
    if not mesh or mesh.get_path_name() != expected["mesh"]:
        return False
    materials = [component.get_material(i) for i in range(component.get_num_materials())]
    if [m.get_path_name() if m else "" for m in materials] != expected["materials"]:
        return False
    if isinstance(component, u.InstancedStaticMeshComponent):
        ts = [component.get_instance_transform(i, world_space=True) for i in range(component.get_instance_count())]
    else:
        ts = [component.get_world_transform()]
    if len(ts) != len(expected["poses"]):
        return False
    for world, old in zip(ts, expected["poses"]):
        local = pose(u.MathLibrary.make_relative_transform(world, actor.get_actor_transform()))
        if any(abs(local[i] - old[i]) > .12 for i in (0, 1, 2)):
            return False
        if any(abs(local[i] - old[i]) > .002 for i in (7, 8, 9)):
            return False
        if abs(sum(local[i] * old[i] for i in (3, 4, 5, 6))) < .9999:
            return False
    return True


root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
folder = root / "WorldGeneration/TemperateHills/FixedLayout"
source_map = root / (PACKAGE[6:] + ".umap")
groups = json.loads((folder / "village-exterior-lod.json").read_text(encoding="utf-8"))
start_stamp = source_map.stat()
world = u.EditorLoadingAndSavingUtils.load_map(PACKAGE)
if not world:
    raise RuntimeError("Saved village unavailable")
actors = {a.get_name(): a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()}
rows = []
for group in groups:
    a = actors.get(group["actor"])
    if not a or a.get_actor_label() != group["label"]:
        continue
    by_name = {c.get_name(): c for c in a.get_components_by_class(u.StaticMeshComponent)}
    parts = [by_name.get(m["component"]) for m in group["parts"]]
    if not all(p and matches(p, m, a) for p, m in zip(parts, group["parts"])):
        continue
    tags = set(map(str, a.tags))
    if parts:
        tags.update(set.intersection(*(set(map(str, p.component_tags)) for p in parts)))
    product = root / (group["proxy"].split(".")[0][6:] + ".uasset")
    rows.append(dict(label=group["label"], actor=a.get_name(), pose=pose(a.get_actor_transform()), tags=sorted(tags),
                     proxy=group["proxy"], kib=math.ceil(product.stat().st_size / 1024),
                     materials=sorted({m for p in group["parts"] for m in p["materials"]})))
u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
end_stamp = source_map.stat()
if (end_stamp.st_size, end_stamp.st_mtime_ns) != (start_stamp.st_size, start_stamp.st_mtime_ns):
    raise RuntimeError("Village changed during authoring")
if not rows:
    raise RuntimeError("No exterior groups matched the saved level")
out = Path(os.environ.get("FPS_VISTA_MANIFEST", str(folder / "village-entry-vista.json")))
pending = out.with_suffix(f".{os.getpid()}.pending")
pending.write_text(json.dumps(dict(map_size=end_stamp.st_size, map_mtime=int(end_stamp.st_mtime), groups=rows),
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
os.replace(pending, out)
u.log(f"Village entry vista manifest saved with {len(rows)} matching groups")
