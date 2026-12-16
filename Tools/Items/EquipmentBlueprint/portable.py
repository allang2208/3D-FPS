"""Portable LOD0 with the reference plate and PBR textures embedded."""
import bpy,sys
from pathlib import Path
root=Path(sys.argv[sys.argv.index('--')+1])
bpy.ops.wm.open_mainfile(filepath=str(root/'EquipmentBlueprint.blend'))
for c in bpy.context.scene.collection.children:
    c.hide_render=c.hide_viewport=c.name!='LOD0'
bpy.context.view_layer.update()
book=bpy.data.collections['LOD0'].objects[0]
bpy.ops.object.select_all(action='DESELECT')
book.select_set(True)
bpy.context.view_layer.objects.active=book
bpy.ops.export_scene.gltf(filepath=str(root/'EquipmentBlueprint.glb'),export_format='GLB',
    use_selection=True,export_yup=True,export_materials='EXPORT',export_animations=False,
    export_tangents=True,export_image_format='AUTO')
print('BOOK_MODEL',root/'EquipmentBlueprint.glb')
