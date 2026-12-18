import bpy,sys,json,os
from pathlib import Path
import numpy as np
from mathutils import Matrix, Vector
t=Path(__file__).resolve().parent; root=t.parents[2]
w=root/'Work/QBZ191ObsidianUE_20261216'
author=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name
v=author/'V5'; src=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(src))
rig=bpy.data.objects['SK_M4_Infima'];rig.data.pose_position='REST'
bpy.context.view_layer.update()
tr=rig.matrix_world@rig.data.bones['WPN_root'].matrix_local
import bmesh
out=author/'UE_20261216/Exports'
out.mkdir(parents=True,exist_ok=True)
# Use V5 as the read-only source. The arms and stock slots of the factory
# skeletal mesh come from the same QBZ191 scene as the existing animation set.
with bpy.data.libraries.load(str(v/'Blend/QBZ191_Obsidian_V5.blend'),link=False) as (lib,objects):
 objects.objects=[n for n in lib.objects if n[:2].isdigit() and ' • ' in n or n=='FIT • WideTrim']
geo={}
slots={}
for obj in objects.objects:
 if not obj or obj.type!='MESH':continue
 key=obj.name[:2]
 if not obj.get('SOURCE_SLOT') and key!='FI':continue
 geo[key]=obj
 obj.parent=None
 for mod in list(obj.modifiers):obj.modifiers.remove(mod)
 obj.data=obj.data.copy()
 for i,material in enumerate(obj.data.materials):
  label='Glass' if 'smoked window' in material.name else material.name[6]
  mn='M_Obsidian_'+label
  obj.data.materials[i]=bpy.data.materials.get(mn) or bpy.data.materials.new(mn)
 obj.data.name='OBS_'+key
 obj.name='OBS_'+key
 bpy.context.scene.collection.objects.link(obj)
 if key in ('01','02','03','04','05','11','12','30'):
  obj.parent=rig
  obj.matrix_parent_inverse=rig.matrix_world.inverted()
  mod=obj.modifiers.new('QBZ191_Rest','ARMATURE');mod.object=rig
bpy.context.view_layer.update()
def export(key,obs,skel=False):
 bpy.ops.object.select_all(action='DESELECT')
 for item in obs:
  item.hide_set(False);item.hide_viewport=False;item.select_set(True)
 bpy.context.view_layer.objects.active=obs[0]
 bpy.context.view_layer.update()
 bpy.ops.export_scene.fbx(filepath=str(out/(key+'.fbx')),use_selection=True,
      object_types=({'ARMATURE','MESH'} if skel else {'MESH'}),axis_forward='-Y',axis_up='Z',
      add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='STRIP')
 slots[key]={o.name:[m.name for m in o.data.materials] for o in obs if o.type=='MESH'}
 print('EXPORTED',key,flush=True)
factory=bpy.data.objects
hands=factory['SK_Manny_Arms_Export']
# Keep the original optional sections so the factory choices remain available
# on this body. Place just their visible end cap at the extended art seam.
cap=factory['QBZ_Part19'];cap.data=cap.data.copy()
bm=bmesh.new();bm.from_mesh(cap.data)
ix=next(i for i,m in enumerate(cap.data.materials) if 'Flash_Hider' in m.name)
bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index!=ix],context='FACES')
bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
bm.to_mesh(cap.data);bm.free();cap.data.update()
mat=cap.data.materials[ix];cap.data.materials.clear();cap.data.materials.append(mat)
for poly in cap.data.polygons:poly.material_index=0
local=tr.inverted()@cap.matrix_world
back=max((local@v.co).y for v in cap.data.vertices)
join_y=(119.65-922.)/1502.
shift=(local.to_3x3().inverted()@Vector((0.,join_y-back,0.)))
cap.data.transform(Matrix.Translation(shift))
fixed=[geo[k] for k in ['01','02','03','04','05','11','12','30']]
factory_parts=[factory[x] for x in ['QBZ_Stock','QBZ_Part12','QBZ_PistolGrip','QBZ_Magazine']]+[cap]
export('SK_QBZ191_Obsidian_Manny',[rig,hands]+fixed+factory_parts,True)
magpose=Matrix(json.loads((root/'SourceAssets/QBZ191Attachments20260913/geometry_inputs.json').read_text())['qbz']['mag0'])
def static(label,ids,frame=tr):
 copies=[]
 for key in ids:
  orig=geo[key]
  ms=orig.data.copy()
  ms.transform(frame.inverted()@orig.matrix_world)
  obj=bpy.data.objects.new(label+'_'+key,ms)
  bpy.context.scene.collection.objects.link(obj);copies.append(obj)
 export('SM_QBZ191_OBS_'+label,copies)
static('Magazine',['40'],tr@magpose)
static('Grip',['50'])
static('Stock',['60','70'])
static('Cheek',['70'])
static('Crown',['20'])
# A factory-root appearance uses the shorter factory end position.
static('CrownFactory',['20'],tr@Matrix.Translation((0,join_y-back,0)))
static('Front',['31'],tr@Matrix.Translation((.000688,-.343514,.1)))
static('Rear',['32'],tr@Matrix.Translation((.000688,.009231,.1)))
static('WideTrim',['FI'])
(out/'slots.json').write_text(json.dumps(dict(meshes=slots,cap_shift=round(100*(back-join_y),6)),indent=2),encoding='utf-8')
