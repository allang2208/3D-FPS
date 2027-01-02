"""把双开门（当前 40 × 200 × 240，占格由门框包围盒算）登记为建造构件（逻辑构件路径，与窗同一套流程）。

门分三档材质，分别归到调色板的木材／石头／大理石栏：条目 `Material` 填对应材质 ID，
`ActorClass` 指向 `/Script/FPSGAME.ColdSteelDoubleDoor`（继承 `AColdSteelWindow` 的双扇平开逻辑），
`Mesh` 只做抽屉缩略图与预览 ghost。

通过 Tools/Build/Invoke-UEPython.ps1 -ScriptPath SourceAssets/DoubleDoor20260918/register_double_door_prefabs_20260918.py 启动，禁止从编辑器内排队。
"""

from pathlib import Path as _Path
import sys as _sys
_project = next(p for p in _Path(__file__).resolve().parents if (p / 'FPSGAME.uproject').is_file())
_sys.path.insert(0, str(_project / 'Tools/Build'))
import ue_python_queue as _queue
_queue.require_ue_ticket(__file__)

import unreal

PALETTE = "/Game/Building/Voxels/Rounded/DA_VoxelBuildPalette"
FRAME_MESH = "/Game/Props/DoubleDoor20260918/SM_DoubleDoorFrame_200"
DOOR_CLASS = "/Script/FPSGAME.ColdSteelDoubleDoor"
# 占格不写死：由门框包围盒逐轴 /20 向上取整算出来（2026-09-18 第四轮高度 2.4 m → 40×200×240 → (2,10,12)）。
# 洞口 = 框高 − 2×边梃、门扇 = 洞口 − 1 cm 缝，都在 build_double_door_meshes 里按 FRAME_H 推。
CELLS = None
ENTRIES = [
    ("double_door_wood", "木双开门（E 键开关·2×2.4 m）", "/Game/Building/Voxels/Rounded/M_Voxel_Wood", "wood"),
    ("double_door_stone", "石双开门（E 键开关·2×2.4 m）", "/Game/Building/Voxels/Rounded/M_Voxel_Stone", "stone"),
    ("double_door_marble", "大理石双开门（E 键开关·2×2.4 m）", "/Game/Props/RomanColumn20260915/M_RomanStone_V2", "marble"),
]


def log(message):
    print("[door-prefab] " + message)


def size_of(path):
    mesh = unreal.load_asset(path)
    if not mesh:
        return None
    extent = mesh.get_bounds().box_extent
    return (round(extent.x * 2, 1), round(extent.y * 2, 1), round(extent.z * 2, 1))


frame_size = size_of(FRAME_MESH)
CELLS = tuple(max(1, int((v + 19.9) // 20)) for v in frame_size) if frame_size else None
exact = all(abs(v - 20.0 * round(v / 20.0)) < 0.6 for v in frame_size) if frame_size else False
log("SM_DoubleDoorFrame_200=%s 占格=%s 逐轴整格=%s" % (
    frame_size, CELLS, "OK" if exact else "CHECK"))

palette = unreal.EditorAssetLibrary.load_asset(PALETTE) or unreal.load_asset(PALETTE)
if not palette:
    raise RuntimeError("palette not loadable")
frame_mesh = unreal.load_asset(FRAME_MESH)
door_class = unreal.load_class(None, DOOR_CLASS)
log("door class=%s frame mesh=%s" % (door_class.get_name() if door_class else None,
                                     frame_mesh.get_name() if frame_mesh else None))
if not door_class or not frame_mesh:
    raise RuntimeError("门类或门框网格缺失：先跑 Build-Editor.ps1 与 build_double_door_meshes_20260918.py")

entries = list(palette.get_editor_property("components") or [])
log("components before=%d" % len(entries))
for entry_id, caption, surface_path, group in ENTRIES:
    surface = unreal.load_asset(surface_path)
    if not surface:
        raise RuntimeError("Missing surface for %s: %s" % (entry_id, surface_path))
    matches = [j for j, x in enumerate(entries) if str(x.get_editor_property("id")) == entry_id]
    if len(matches) > 1:
        raise RuntimeError("Duplicate entry " + entry_id)
    entry = entries[matches[0]] if matches else unreal.VoxelBuildPrefab()
    entry.set_editor_property("id", entry_id)
    entry.set_editor_property("display_name", unreal.Text(caption))
    entry.set_editor_property("mesh", frame_mesh)
    entry.set_editor_property("surface", surface)
    entry.set_editor_property("footprint", unreal.IntVector(CELLS[0], CELLS[1], CELLS[2]))
    entry.set_editor_property("pivot_offset_cm", unreal.Vector(0.0, 0.0, 0.0))
    entry.set_editor_property("material", unreal.Name(group))
    entry.set_editor_property("actor_class", door_class)
    entry.set_editor_property("actor_offset_cm", unreal.Vector(0.0, 0.0, 0.0))
    if matches:
        entries[matches[0]] = entry
    else:
        entries.append(entry)
    log("entry %-20s cells=%s class=%s group=%s surface=%s" % (
        entry_id, CELLS, door_class.get_name(), group, surface.get_name()))

palette.modify()
palette.set_editor_property("components", entries)
saved = unreal.EditorLoadingAndSavingUtils.save_packages([unreal.load_package(PALETTE)], False)
if not saved:
    raise RuntimeError("调色板保存失败")
log("saved=%s" % saved)

back = unreal.EditorAssetLibrary.load_asset(PALETTE) or unreal.load_asset(PALETTE)
for entry in back.get_editor_property("components") or []:
    mesh = entry.get_editor_property("mesh")
    actor = entry.get_editor_property("actor_class")
    log("readback %-20s cells=%s group=%-7s mesh=%s actor=%s" % (
        str(entry.get_editor_property("id")), str(entry.get_editor_property("footprint")),
        str(entry.get_editor_property("material")),
        mesh.get_name() if mesh else "None", actor.get_name() if actor else "None"))
log("done")
