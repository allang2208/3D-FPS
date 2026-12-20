import bpy as b
from mathutils import Vector
print('scene scale',b.context.scene.unit_settings.scale_length)
for o in list(b.context.scene.objects)[:50]:
 print('O',o.name,o.type,tuple(round(x,3) for x in o.dimensions),tuple(round(x,3) for x in o.location), [m.name for m in o.data.materials][:20] if o.type=='MESH' else '')
print(len(b.context.scene.objects),[e.name for e in b.context.preferences.addons['cycles'].preferences.get_devices_for_type("OPTIX")])
