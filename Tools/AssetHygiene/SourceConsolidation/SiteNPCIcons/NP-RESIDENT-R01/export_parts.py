"""Use Blender 5.1 in background, with --factory-startup --disable-autoexec and the fresh staging path."""
import sys, json, os, hashlib, runpy, gzip, struct, math
from pathlib import Path
import bpy
import numpy as np
here=Path(sys.argv[sys.argv.index('--')+1]).resolve()
os.chdir(here)
role=sys.argv[-1]
def open_scene(path):
 p=here/path
 bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
 if list(bpy.data.libraries):raise ValueError('Linked library not registered')
 # Package geometry independently of view/render caches.
 return [x for x in bpy.context.scene.objects if x.type=='MESH']
def digest(p):
 with p.open('rb')as h:return hashlib.file_digest(h,'sha256').hexdigest()
def meshstat(objects):
 result={}
 for o in objects:
  mesh=o.data;mesh.calc_loop_triangles()
  v=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',v)
  idx=np.empty(len(mesh.loop_triangles)*3,np.int32);mesh.loop_triangles.foreach_get('vertices',idx)
  result[o.name]=dict(vertices=len(mesh.vertices),triangles=len(mesh.loop_triangles),groups=len(o.vertex_groups),slots=[s.name for s in o.material_slots],vertexDigest=hashlib.sha256(v.tobytes()+idx.tobytes()).hexdigest())
 return result
def select(rig,meshes):
 bpy.ops.object.select_all(action='DESELECT')
 for obj in [rig,*meshes]:
  obj.hide_set(False);obj.hide_viewport=False;obj.select_set(True)
 bpy.context.view_layer.objects.active=rig
 bpy.context.view_layer.update()
def exported(dest,**kw):
 status=bpy.ops.export_scene.fbx(filepath=str(here/dest),use_selection=True,add_leaf_bones=False,apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',**kw)
 assert 'FINISHED' in status and (here/dest).stat().st_size>2048
 return dict(file=dest,bytes=(here/dest).stat().st_size,sha256=digest(here/dest))
def bake(clip,armature):
 select(armature,[])
 sc=bpy.context.scene
 assert armature.animation_data and armature.animation_data.action
 r=exported(clip+'.fbx',object_types={'ARMATURE'},use_mesh_modifiers=False,use_armature_deform_only=False,armature_nodetype='NULL',bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,bake_anim_step=1.0,bake_anim_simplify_factor=0.0,axis_forward='Y',axis_up='Z')
 return dict(export=r,bones=len(armature.data.bones),frameRange=[sc.frame_start,sc.frame_end],fps=sc.render.fps/sc.render.fps_base,action=armature.animation_data.action.name)
def one_arm():
 arm=[obj for obj in bpy.context.scene.objects if obj.type=='ARMATURE']
 assert len(arm)==1, str(arm)
 return arm[0]
def jsonfile(p):return json.loads((here/p).read_bytes())
record={}
if role=='CHEF':
 code=runpy.run_path(str(here/'Tools/VillageChef/chef_blend_export.py'))
 open_scene('VillageChef_R1.blend')
 meshes=[bpy.data.objects[n]for n in ['SK_Chef_Body','SK_VillageChef_Head','SK_Chef_Workwear']]
 names=sorted({s.material.name.split('.')[0] for o in meshes for s in o.material_slots if s.material})
 target=here/'geometry.json.gz'
 nv,nt=code['serialize_ue_geometry'](meshes,target,names)
 rec=jsonfile('geometry_ready.json')
 assert nt==rec['total_triangles'] and names==rec['material_slots']
 with gzip.open(target,'rb')as st:hashval=hashlib.file_digest(st,'sha256').hexdigest()
 record=dict(meshes=meshstat(meshes),slots=names,vertices=nv,triangles=nt,geometryPayload=hashval)
elif role=='BAKER':
 code=runpy.run_path(str(here/'Tools/VillageBaker/assemble_export.py'))
 open_scene('VillageBaker_R1.blend')
 rec=jsonfile('geometry_ready.json')
 meshes=[bpy.data.objects[n]for n in rec['mesh_parts']]
 rig=one_arm(); assert len(rig.data.bones)==rec['native_bones']
 assert all(i.packed_file for i in bpy.data.images if i.source=='FILE' and i.users and i.name in rec['packed_images'])
 rig.name='Armature';rig.hide_set(False);rig.hide_viewport=False
 for obj in meshes:code['apply_export_mask'](obj)
 code['fbx_channels'](meshes,jsonfile('channels.json'))
 select(rig,meshes)
 fbx=exported(rec['skeletal_fbx'],object_types={'ARMATURE','MESH'},global_scale=1.0,axis_forward='-Z',axis_up='Y',primary_bone_axis='X',secondary_bone_axis='-Y',bake_anim=False,use_mesh_modifiers=True,mesh_smooth_type='FACE',path_mode='COPY',embed_textures=True,use_custom_props=False)
 record=dict(meshes=meshstat(meshes),bones=len(rig.data.bones),fbx=fbx)
elif role=='TAVERN':
 rigpath='TavernKeeper_Rig_Clean.blend'
 meshes=open_scene(rigpath);rig=one_arm();select(rig,meshes)
 metadata=jsonfile('rig_rebuild_report.json')
 assert len(rig.data.bones)==metadata['bones_after']==72 and sum(len(o.data.vertices)for o in meshes)==metadata['verts_after']
 extra=dict(object_types={'ARMATURE','MESH'},use_armature_deform_only=False,armature_nodetype='NULL',bake_anim=False,axis_forward='Y',axis_up='Z',use_mesh_modifiers=False,path_mode='RELATIVE',embed_textures=False)
 record=dict(meshes=meshstat(meshes),bones=72,fbx=exported('SK_TavernKeeper.fbx',**extra),actions=[])
 for clip in jsonfile('polish_v2_summary.json')['clips']:
  name=clip['clip_name'];open_scene(name+'.blend')
  item=bake(name,one_arm());item['requestedFrames']=clip['dst_frames']
  assert item['fps']==clip['dst_fps'] and item['bones']==72
  record['actions'].append(item)
 assert len(record['actions'])==5
elif role=='NUN':
 open_scene('Nun_Crossed_Idle_R7.blend')
 record['action']=bake('A_Nun_Idle_Crossed_R7',one_arm())
 record['grooms']={}
 for name in ['Nun_LowBun_Core_R5','Nun_LowBun_Loose_R5']:
  bpy.ops.wm.read_factory_settings(use_empty=True)
  points=np.load(here/(name+'_points.npy'),allow_pickle=False)
  curve=bpy.data.curves.new(name,'CURVE');curve.dimensions='3D';curve.resolution_u=1
  ob=bpy.data.objects.new(name,curve);bpy.context.scene.collection.objects.link(ob);ob['groom_group_id']=0;ob['groom_guide']=0
  for strand in points:
   sp=curve.splines.new('POLY');sp.points.add(len(strand)-1);sp.points.foreach_set('co',np.c_[strand,np.ones(len(strand))].ravel())
  bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
  dest=here/(name+'.abc')
  status=bpy.ops.wm.alembic_export(filepath=str(dest),start=1,end=1,selected=True,as_background_job=False,export_custom_properties=True,curves_as_mesh=False,global_scale=1.)
  assert 'FINISHED' in status and dest.stat().st_size>10000
  record['grooms'][name]=dict(strands=len(points),pointsPerStrand=points.shape[1],bytes=dest.stat().st_size,sha256=digest(dest))
 nape=jsonfile('nape_cards.json')
 extra=jsonfile('nape_saved.json')
 assert len(nape['positions'])==extra['source_vertices'] and len(nape['triangles'])==extra['triangles']
 mesh=bpy.data.meshes.new('SK_Nun_NapeHair_R10');mesh.from_pydata(nape['positions'],[],nape['triangles']);mesh.update()
 record['nape']=dict(vertices=len(mesh.vertices),triangles=len(mesh.polygons))
 (here/'NapeGeometry.obj').write_text('\n'.join('v %.9f %.9f %.9f'%tuple(v.co)for v in mesh.vertices)+'\n'+'\n'.join('f %s'%' '.join(str(i+1) for i in f.vertices)for f in mesh.polygons),encoding='ascii')
else:raise KeyError(role)
(here/'export.json').write_text(json.dumps(record,indent=2,ensure_ascii=False),encoding='utf8')
print('EXPORTED',role,flush=True)
