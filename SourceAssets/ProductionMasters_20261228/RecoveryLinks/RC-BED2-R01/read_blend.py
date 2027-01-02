"""Read back the just-saved editable scene, without rendering or loading a user profile."""
import bpy
import json
import sys
from pathlib import Path

work = Path(__file__).resolve().parent
sys.path.insert(0, str(work))
from mesh_diagnostics import diagnose

folder = work / "RevisedSource"
bpy.ops.wm.open_mainfile(filepath=str(folder / "PlantingBed_2m_V2_UVFixed_Editable.blend"),
                         load_ui=False, use_scripts=False)
assert not bpy.data.libraries
images = []
for image in bpy.data.images:
    if image.source != "FILE" or not image.filepath:
        continue
    local = Path(bpy.path.abspath(image.filepath)).resolve()
    relative = image.filepath.replace("\\", "/")
    assert relative.startswith("//textures/") and local.parent == folder / "textures" and local.is_file(), image.filepath
    images.append(relative)
slots = {obj.name:[round(x, 5) for x in obj.matrix_world.translation]
         for obj in bpy.data.objects if obj.name.startswith("PlantSlot_")}
summary = dict(mesh=diagnose(bpy.data.objects["SM_PlantingBed_2m"]), slots=slots,
               images=sorted(images), blender=bpy.app.version_string)
(work / "saved-scene.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
