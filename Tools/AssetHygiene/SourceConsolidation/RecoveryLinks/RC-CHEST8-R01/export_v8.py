"""Blender 5.1 background exporter for the delivered, packed Ritual V8 edit."""
import json
from pathlib import Path
import bpy

folder = Path(__file__).resolve().parent
source = folder / 'warehouse_chest_ritual_v8.blend'
output = source.with_suffix('.glb')
if output.exists() or not (folder / '.ritual-v8-work').is_file():
    raise RuntimeError("Run rebuild.py in a fresh project Work directory")
bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
if bpy.data.libraries:
    raise RuntimeError("Linked Blender libraries are not allowed")
packed = []
for image in bpy.data.images:
    if image.source in {'FILE', 'SEQUENCE', 'MOVIE', 'TILED'}:
        if not image.packed_files:
            raise RuntimeError(f"Unpacked image {image.name!r}")
        packed.append(image.name)

root = bpy.data.objects['WarehouseChest']
hinge = bpy.data.objects['LidHinge']
latch = bpy.data.objects['WarehouseChest_LidLatch']
bpy.context.scene.frame_set(0)
bpy.ops.object.select_all(action='DESELECT')
objects = [root, *root.children_recursive]
for obj in objects:
    obj.select_set(True)
tracks = {}
for obj in (hinge, latch):
    tracks[obj.name] = []
    for track in obj.animation_data.nla_tracks:
        track.mute = False
        tracks[obj.name].append(track.name)

mesh_info = {obj.name: [len(obj.data.vertices), len(obj.data.polygons)]
             for obj in objects if obj.type == 'MESH'}
result = bpy.ops.export_scene.gltf(
    filepath=str(output), export_format='GLB', use_selection=True,
    export_animations=True, export_animation_mode='NLA_TRACKS',
    export_nla_strips=True, export_force_sampling=True, export_frame_range=False)
if 'FINISHED' not in result or not output.is_file():
    raise RuntimeError("Export failed")
(folder / 'export.json').write_text(json.dumps(dict(
    blender=bpy.app.version_string, libraries=[], packedImages=packed,
    meshes=mesh_info, animationTracks=tracks), indent=2), encoding='utf-8')
