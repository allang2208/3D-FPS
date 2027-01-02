"""Blender-only export of the approved packed master. No search paths or automatic unpacking."""
from pathlib import Path
import bpy
import json
import hashlib

root = Path(__file__).resolve().parent
master = root / "BlastFurnace.blend"
bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
if bpy.data.libraries:
    raise RuntimeError("Unexpected linked input in furnace master")
images = {}
texture_dir = root / "Textures"
texture_dir.mkdir()
for img in bpy.data.images:
    if img.type != 'IMAGE' or img.source != "FILE":
        continue
    if not img.packed_file:
        raise RuntimeError(("External image", img.name))
    name = img.filepath.replace(chr(92), "/").rsplit("/", 1)[-1]
    if not name.startswith("BlastFurnace_") or not name.endswith(".png"):
        raise ValueError((img.name, img.filepath))
    data = img.packed_file.data
    images[name] = hashlib.sha256(data).hexdigest()
    with (texture_dir / name).open("xb") as fp:
        fp.write(data)
if len(images) != 35:
    raise ValueError(images)
furnace = bpy.data.objects["SM_BlastFurnace"]
bpy.ops.object.select_all(action='DESELECT')
furnace.select_set(True)
bpy.context.view_layer.objects.active = furnace
bpy.ops.export_scene.fbx(
    filepath=str(root / 'SM_BlastFurnace.fbx'), use_selection=True, object_types={'MESH'}, apply_unit_scale=True,
    apply_scale_options='FBX_SCALE_ALL', axis_forward='-Y', axis_up='Z',
    use_mesh_modifiers=True, mesh_smooth_type='FACE', use_tspace=True,
    add_leaf_bones=False, bake_anim=False)
with (root / "extracted.json").open("x", encoding="utf-8") as fp:
    json.dump(dict(textures=images, dimensionCM=[round(v * 100, 4) for v in furnace.dimensions],
                   materials=[x.name for x in furnace.data.materials], polygons=len(furnace.data.polygons),
                   vertices=len(furnace.data.vertices)), fp, indent=2)
