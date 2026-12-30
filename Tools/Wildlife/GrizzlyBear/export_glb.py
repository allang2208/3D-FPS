"""Build the complete 4K LOD0 grizzly as a portable animated GLB in metres."""
from pathlib import Path
import sys
import bpy

version=Path(bpy.data.filepath).stem.split('_')[-1]
dest=Path(sys.argv[sys.argv.index('--')+1])/'Exports'/f'GrizzlyBear_{version}.glb'
arm=bpy.data.objects['Armature']
mesh=bpy.data.objects['SK_GrizzlyBear_LOD0']
scene=bpy.context.scene
bpy.ops.object.select_all(action='DESELECT')
# These edits live in this export process only. The .blend and UE FBX use cm.
scene.unit_settings.scale_length=1.
container=bpy.data.objects.new('GrizzlyBear',None)
scene.collection.objects.link(container)
arm.parent=container
container.scale=(.01,.01,.01)
container['Origin']='Grab3D Grizzly Bear, Meshy-assisted. Keep clips with this bear.'
for ob in (mesh,arm,container):
    ob.hide_set(False)
    ob.hide_render=False
    ob.select_set(True)
bpy.context.view_layer.objects.active=arm
bpy.ops.export_scene.gltf(filepath=str(dest),export_format='GLB',use_selection=True,
                          export_skins=True,export_animations=True,
                          export_animation_mode='ACTIONS',export_anim_single_armature=True,
                          export_force_sampling=True,export_frame_range=False,
                          export_rest_position_armature=True,export_extras=True,
                          export_materials='EXPORT',export_yup=True)
print('Saved',dest)
