import bpy,sys,json,os
from pathlib import Path
import numpy as np
from mathutils import Matrix, Vector
t=Path(__file__).resolve().parent; root=t.parents[2]
w=root/'Work'/t.parent.name/t.name
author=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name
v=author; src=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(src))
rig=bpy.data.objects['SK_M4_Infima'];rig.data.pose_position='REST'
bpy.context.view_layer.update()
tr=rig.matrix_world@rig.data.bones['WPN_root'].matrix_local
import bmesh
out=author/t.name/'Exports'
out.mkdir(parents=True,exist_ok=True)
# Use R3.1 as the read-only source. The arms and stock slots of the factory
# skeletal mesh come from the same QBZ191 scene as the existing animation set.
with bpy.data.libraries.load(str(v/'Blend/QBZ191_Argent_R3_1.blend'),link=False) as (lib,objects):
 objects.objects=[n for n in lib.objects if n[:2].isdigit() and '  /  ' in n]
geo={}
slots={}
for obj in objects.objects:
 if not obj or obj.type!='MESH' or not obj.get('SOURCE_SLOT'):continue
 key=obj.name.split()[0]
 geo[key]=obj
 obj.parent=None
 for mod in list(obj.modifiers):obj.modifiers.remove(mod)
 obj.data=obj.data.copy()
 atlas=obj['TextureSet'][0]
 scale=key.startswith(('11.','12.')) and key!='11.8'
 mn='M_Argent_'+('Scales' if scale else atlas)
 obj.data.materials.clear();obj.data.materials.append(bpy.data.materials.get(mn) or bpy.data.materials.new(mn))
 if scale:
  # UV1.x is constant across every vertex of this rigid lamella. 0..6 travel from the receiver to the tip.
  index=7-int(key.split('.')[1])
  code=(index+(8 if key.startswith('12.') else 0)+.5)/16.
  uv=obj.data.uv_layers.new(name='UV1_Sequence',do_init=False)
  uv.data.foreach_set('uv',np.tile(np.array([code,.5],'f'),len(obj.data.loops)))
  obj.data.uv_layers.active_index=0
 obj.data.name=obj.name='ARG_'+key.replace('.','_')
 bpy.context.scene.collection.objects.link(obj)
 if key[:2] not in ('14','16','17','20','21','22','23','24'):
  obj.parent=rig
  obj.matrix_parent_inverse=rig.matrix_world.inverted()
  mod=obj.modifiers.new('QBZ191_Rest','ARMATURE');mod.object=rig
assert len(geo)==40,sorted(geo)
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
join_y=(161.-795.)*1.22/1502.
shift=(local.to_3x3().inverted()@Vector((0.,join_y-back,0.)))
cap.data.transform(Matrix.Translation(shift))
fixed=[obj for obj in geo.values() if obj.parent==rig]
factory_parts=[factory[x] for x in ['QBZ_Stock','QBZ_Part12','QBZ_PistolGrip','QBZ_Magazine']]+[cap]
export('SK_QBZ191_Argent_Manny',[rig,hands]+fixed+factory_parts,True)
magpose=Matrix(json.loads((root/'SourceAssets/QBZ191Attachments20260913/geometry_inputs.json').read_text())['qbz']['mag0'])
def static(label,ids,frame=tr):
 copies=[]
 for key in ids:
  orig=geo[key]
  ms=orig.data.copy()
  ms.transform(frame.inverted()@orig.matrix_world)
  obj=bpy.data.objects.new(label+'_'+key,ms)
  bpy.context.scene.collection.objects.link(obj);copies.append(obj)
 export('SM_QBZ191_ARG_'+label,copies)
static('Grip',['20.1'])
static('Stock',['21.1','22','23','24'])
static('Crown',['14.1'])
static('CrownFactory',['14.1'],tr@Matrix.Translation((0,join_y-back,0)))
def pivot(x,y):return (.000688,(x-795.)*1.22/1502.,(306.35-y)*1.22/1502.+.060775)
front=pivot(354,262);rear=pivot(810,258.9)
static('Front',['16','16.1'],tr@Matrix.Translation(front))
static('Rear',['17','17.1'],tr@Matrix.Translation(rear))
(out/'slots.json').write_text(json.dumps(dict(meshes=slots,cap_shift=back-join_y,front=front,rear=rear),indent=2),encoding='utf-8')
