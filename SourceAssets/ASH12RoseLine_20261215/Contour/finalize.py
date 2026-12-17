"""Set the saved Blender layout and collection navigation on new distribution copies only."""
import bpy,sys,math,json,shutil
from pathlib import Path
from mathutils import Vector
D=Path(__file__).resolve().parent
W=D.parents[2]/'Work/ASH12RoseLine_20261215_R3'
P=W/'Package'
release=W/'Release'
release.mkdir(exist_ok=True)
for f in P.glob('*.blend'):
 bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False)
 sc=bpy.context.scene
 bpy.context.preferences.filepaths.save_version=0
 sc.render.resolution_x=3360;sc.render.resolution_y=1890
 sc.render.resolution_percentage=100
 sc.render.filepath='//Renders/RoseLine_'
 for screen in bpy.data.screens:
  for area in screen.areas:
   if area.type=='VIEW_3D':
    sp=area.spaces.active
    sp.overlay.show_overlays=False
    sp.region_3d.view_location=Vector((.247,0,-.137))
    sp.region_3d.view_rotation=Vector((-.24,-1,-.23)).to_track_quat('-Z','Y')
    sp.region_3d.view_distance=1.07
    sp.region_3d.view_perspective='ORTHO'
    sp.clip_start=.001;sp.clip_end=250
    sp.shading.type='MATERIAL';sp.shading.use_scene_world=False;sp.shading.use_scene_lights=False;sp.shading.studiolight_background_alpha=0.
    sp.shading.show_cavity=True;sp.shading.cavity_type='BOTH';sp.shading.show_object_outline=False
   if area.type=='PROPERTIES':area.spaces.active.context='OBJECT'
 for c in sc.collection.children:
  if c.name[:2] in ('90','80','01','02','03'):
   c.color_tag={'01':'COLOR_01','02':'COLOR_08','03':'COLOR_05','80':'COLOR_04','90':'COLOR_07'}[c.name[:2]]
 # Transmissive Cycles shader for the saved render. A lighter preview branch
 # prevents the editing view from turning the whole optical insert opaque.
 glass=sc.objects['16  Resin']
 body=glass.data.materials[0]
 t=body.node_tree
 n=t.nodes
 orig=next(q for q in n if q.type=='OUTPUT_MATERIAL')
 orig.target='CYCLES'
 out=n.new('ShaderNodeOutputMaterial');out.target='EEVEE';out.location=(520,-380)
 l=t.links.new
 ev=n.new('ShaderNodeBsdfPrincipled');ev.location=(-365,-960);ev.label='Real-time preview'
 ev.inputs['Base Color'].default_value=(.105,.125,.15,1)
 ev.inputs['Metallic'].default_value=.38
 ev.inputs['Roughness'].default_value=.18
 trans=next(q for q in n if q.type=='BSDF_TRANSPARENT')
 blend=n.new('ShaderNodeMixShader');blend.location=(242,-440)
 angle=n.new('ShaderNodeFresnel');angle.inputs['IOR'].default_value=1.485;angle.location=(-333,-750)
 minimum=n.new('ShaderNodeMath');minimum.operation='ADD';minimum.inputs[1].default_value=.065;minimum.location=(-82,-722)
 l(angle.outputs[0],minimum.inputs[0]);l(minimum.outputs[0],blend.inputs[0]);l(trans.outputs[0],blend.inputs[1]);l(ev.outputs[0],blend.inputs[2]);l(blend.outputs[0],out.inputs[0])
 body.surface_render_method='DITHERED'
 for ob in sc.objects:
  if ob.name.startswith('Reflection •'):ob.hide_set(True)
 glass.users_collection[0].color_tag='COLOR_06'
 cell=sc.objects['09  Cell'];pad=sc.objects['11  Pillow']
 cell['asset_role']='弹匣  /  Magazine';pad['asset_role']='托腮板  /  Cheek pad'
 for o in sc.objects:
  if o.get('atlas'):o['texture_set']=o.get('atlas')+' • 4096'
 sc['asset']='ASH-12  /  ROSELINE';sc['edition']='Blender • Contour 03'
 if 'Studio' in f.name:
  ctrl=next(o for o in sc.objects if o.name.startswith('00   |   EQUIP'))
  for name in ['Cell','Pad','Spur','Side','Optic','Nose']:ctrl[name]=0
  ctrl.update_tag()
 else:ctrl=sc.objects['12  Grip']
 bpy.ops.object.select_all(action='DESELECT')
 ctrl.select_set(True);bpy.context.view_layer.objects.active=ctrl
 sc.frame_set(1);bpy.context.view_layer.update()
 for im in bpy.data.images:
  if im.name.startswith('T_RL_'):
   im.filepath=bpy.path.relpath(im.filepath,start=str(P))
 bpy.ops.wm.save_as_mainfile(filepath=str(release/f.name),compress=True,relative_remap=False)
for d in ('Textures','UV'):
 shutil.copytree(P/d,release/d,dirs_exist_ok=True)
shutil.copy2(P/'SlotIndex.json',release/'SlotIndex.json')
