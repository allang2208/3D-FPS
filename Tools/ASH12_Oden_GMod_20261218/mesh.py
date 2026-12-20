"""Read the live authors' .blend meshes into a shared rear-sight frame. No source saves."""
import bpy, os, json, numpy as np
from pathlib import Path
tool=Path(__file__).resolve().parent
root=tool.parents[1]
lib=Path(os.environ.get('FPS_WEAPON_ART','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
job=root/'Work'/tool.name
files=dict(original=root/'SourceAssets/ASH12Surface20260919/ASH12_Surface_Editable.blend',
           ext=root/'SourceAssets/ASH12ExtendedMagazine20260919/ASH12_ExtMag30_Editable.blend',
           ex=lib/'ASH12EclipseX_20261215/Signal/EclipseSignal.blend',
           long=lib/'ASH12EclipseX_20261215/Solar/EclipseX_Long.blend',
           rose=lib/'ASH12RoseLine_20261215/Slim_20261217/ASH12_RoseLine_Slim.blend',
           trims=lib/'ASH12SignatureParts_20261217/Art/ASH12_Signature_Parts.blend')
F=np.array(json.loads((root/'SourceAssets/ASH12UniversalAttachments20260919/authoring_inputs.json').read_text())['rail_frame'])
C=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
def arr(d,k,n,t='f'):
 a=np.empty(len(d)*n,t); d.foreach_get(k,a);return a.reshape(-1,n)
meta=[];buffers={}
for key,path in files.items():
 bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
 variant={'original':'OT','ext':'OT','ex':'EX','rose':'RL','long':'EX','trims':'RL'}[key]
 native=key in ('original','ext')
 for ob in list(bpy.context.scene.objects):
  if native and ob.name!=('ASH12_Export' if key=='original' else 'SM_ASH12_ExtMag30'):continue
  if key=='trims' and ob.name not in ('SM_ASH_Rose20','SM_ASH_Rose30'):continue
  label=ob.type=='FONT' and ob.name.startswith(('RL ','Label '))
  if not native and not label and (not ob.get('atlas') or ob.name.startswith(('Display','09  Cell')) and key=='rose'):continue

  if key=='long' and ob.name!='SM_ASH12_EclipseX_Long':continue
  if label:
   ob.data.bevel_depth=0.;ob.data.extrude=0.;ob.data.resolution_u=3;ob.data.fill_mode='FRONT'
   bpy.context.view_layer.update()
   me=bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
  else:me=ob.data
  me.calc_loop_triangles()
  if not len(me.loop_triangles):continue
  p=arr(me.vertices,'co',3)
  ix=arr(me.loops,'vertex_index',1,'i').ravel()
  no=arr(me.corner_normals,'vector',3)
  uv=arr(me.uv_layers.active.data,'uv',2) if me.uv_layers.active and not label else np.zeros((len(ix),2))
  tri=arr(me.loop_triangles,'loops',3,'i')
  mid=arr(me.loop_triangles,'material_index',1,'i').ravel()
  if native:
   p=(p-F[:3,3])@F[:3,:3];no=no@F[:3,:3]
  elif label:
   M=np.array(ob.matrix_world);p=p@M[:3,:3].T+M[:3,3];no=no@M[:3,:3].T
  buf=np.column_stack([(p[ix]@C.T)*100,no@C.T,uv]).astype('f')
  if native:
   ids=[g.name for g in ob.vertex_groups]
   grp=np.array([ids[max(v.groups,key=lambda z:z.weight).group] if v.groups else 'WPN_root' for v in me.vertices])
   bns=grp[ix[tri[:,0]]]
  else:bns=np.array([ob.get('socket','WPN_root')]*len(tri))
  if key in ('ext','trims','long'): bns[:]='WPN_SOCKET_Magazine'
  for bone in np.unique(bns):
   for mi in np.unique(mid[bns==bone]):
    sel=tri[(bns==bone)&(mid==mi)]
    stream=buf[sel.ravel()].copy()
    bone_id='WPN_SOCKET_Magazine' if key in ('ext','trims','long') else str(bone)
    if key=='rose' and ob.name.startswith('14  '):bone_id='WPN_MagRelease'
    size=0
    if bone_id=='WPN_SOCKET_Magazine':
     size=30 if key in ('ext','long') or ob.name.endswith('Rose30') else 20
     if key=='ex' and ob.name.startswith('00.4'):size=0
    atlas=me.materials[mi].name[2:] if native else 'Ink_'+variant if label else variant+'_'+ob['atlas']
    if key=='long':atlas='Solar_C_Trim'
    if key=='rose' and ob.name.startswith('16  Resin'):atlas='Glass_RL'
    meta.append([variant,ob.name,bone_id,atlas,size])
    buffers[str(len(meta)-1)]=stream
    if bone_id!='WPN_root':
     print(variant,ob.name,bone_id,atlas,size,len(sel),stream[:,:3].min(0).round(2),stream[:,:3].max(0).round(2),flush=True)
np.savez(job/'body.npz',**buffers)
(job/'mesh.json').write_text(json.dumps(meta,ensure_ascii=False,indent=1),'utf8')
print('SAVED',len(meta))
