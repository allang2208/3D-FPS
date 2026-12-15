"""Fixed camera contact review on the real skinned monster."""
import bpy, os, sys, math
from pathlib import Path
from mathutils import Vector
src=Path(os.environ['CHOIR_SOURCE'])
work=Path(os.environ['CHOIR_WORK'])
args=sys.argv[sys.argv.index('--')+1:]
version=4 if 'V4' in args else 3 if 'V3' in args else 2
pair_hands='right' in args
bpy.ops.wm.open_mainfile(filepath=str(src/'Blender'/('Choir_Strikes_V%d.blend'%version)))
scene=bpy.context.scene
rig=bpy.data.objects['Armature']
mesh=bpy.data.objects['SK_AbyssalChoirMatriarch']
for ob in scene.objects:
    if ob.type=='MESH':ob.hide_render=ob!=mesh
for mat in mesh.data.materials:
    if mat and mat.use_nodes:
        nodes=mat.node_tree.nodes
        for nd in nodes:
            if nd.type=='TEX_IMAGE' and nd.image and nd.image.name.startswith('texture_0') and 'metallic' not in nd.image.name:nodes.active=nd
scene.render.engine='BLENDER_WORKBENCH'
scene.render.resolution_x=576
scene.render.resolution_y=432
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.render.film_transparent=False
scene.view_settings.view_transform='Standard'
scene.display.render_aa='FXAA'
shade=scene.display.shading
shade.light='STUDIO'
shade.studio_light='paint.sl'
shade.color_type='TEXTURE'
shade.show_specular_highlight=True
shade.show_cavity=True
shade.cavity_type='WORLD'
shade.curvature_ridge_factor=1.35
shade.cavity_valley_factor=1.18
shade.show_object_outline=False
shade.show_shadows=False
scene.world=bpy.data.worlds.new('ReferenceWorld')
scene.world.color=(.115,.135,.165)
cam=bpy.data.cameras.new('PoseCamera')
obj=bpy.data.objects.new('PoseCamera',cam)
scene.collection.objects.link(obj)
scene.camera=obj
cam.type='ORTHO'
cam.clip_start=1
cam.clip_end=8000
scene.frame_start=0
scene.frame_end=110
for tag in (['Rake'] if version==4 else ['Bite','Rake']):
    mid=Vector((0,-(68 if version>=3 else 32),211))
    cam.ortho_scale=760 if tag=='Bite' else 820 if version==4 else 790
    obj.location=mid+(Vector((1450,-450,140)) if tag=='Bite' else Vector((0 if pair_hands else 230,-1710,545)))
    obj.rotation_euler=(mid-obj.location).to_track_quat('-Z','Y').to_euler()
    for rev in (['Left','Right'] if pair_hands else [version-1,version]):
        if 'keys' in args and rev!=version:continue
        if pair_hands:
            clip='A_Choir_RakeRight_V4' if rev=='Right' else 'A_Choir_Rake_V4'
        else:
            clip='A_Choir_'+tag+('_V%d'%rev if rev>=2 else '')
        rig.animation_data.action=bpy.data.actions[clip]
        frames=([0,16,24,27,30,36,46,59] if tag=='Bite' else [0,20,30,34,36,43,54,65]) if 'keys' in args else range(0,1+int(rig.animation_data.action.frame_range[1]))
        folder=work/('keys' if 'keys' in args else 'pair')/(tag+str(rev))
        if 'keys' in args and version==3:
            frames=[0,12,18,21,23,27,33,47] if tag=='Bite' else [0,21,31,36,40,45,54,62]
        if 'keys' in args and version==4:
            frames=[0,13,18,23,25,29,33,45]
        folder.mkdir(exist_ok=True,parents=True)
        for i,f in enumerate(frames):
            scene.frame_set(f)
            scene.render.filepath=str(folder/('%03d.png'%i))
            bpy.ops.render.render(write_still=True)
print('CHOIR_REVIEW_DONE')
