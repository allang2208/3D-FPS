"""Move radius pivots to anatomical stations and regenerate helper rotation channels on all clips."""
import bpy,os,numpy as np, json
from pathlib import Path
from mathutils import Quaternion,Vector,Matrix
def bind(a,s,study):
 raw=np.load(Path(os.environ['SW_V9'])/'Study/surface.npz');adj=np.load(study/'surface.npz')
 w=adj['weights'];ix=adj['indices'];xx=adj['xyz'];seg=adj['labels'];rig=np.load(study/'poses.npz')
 names=rig['names'].tolist()
 info={}
 for i,n in enumerate(adj['parts']):
  mask=(seg==i)&(((xx!=raw['xyz']).any(axis=1))|((ix!=raw['indices']).any(axis=1))|((abs(w-raw['weights'])>1.e-6).any(axis=1)))
  if not mask.any():continue
  ob=bpy.data.objects[str(n)];me=ob.data;groups=ob.vertex_groups
  ids=np.where(mask)[0];indices=(ids-np.nonzero(seg==i)[0][0]).tolist()
  for g in groups:g.remove(indices)
  for j,k in zip(indices,ids):
   me.vertices[j].co=xx[k]
   for h,q in zip(ix[k],w[k]):
    if q>0:
     gn=names[h];group=groups.get(gn) or groups.new(name=gn)
     group.add([j],float(q),'REPLACE')
  me.update()
  info[str(n)]=len(ids)
 s.frame_set(0);a.animation_data.action=None
 for b in a.pose.bones:b.matrix_basis=Matrix.Identity(4)
 bpy.ops.object.select_all(action='DESELECT');a.select_set(True);bpy.context.view_layer.objects.active=a
 bpy.ops.object.mode_set(mode='EDIT')
 eb=a.data.edit_bones
 stations=[('ProximalRoll',.32,.26),('Pronation',.64,.62),('DistalRoll',.84,.92),('WristArc',1.,1.)]
 for side in ['Left','Right']:
  el=eb['mixamorig:'+side+'ForeArm'];h=eb['mixamorig:'+side+'Hand']
  d=h.head-el.head
  for tag,t,_ in stations:
   bn=eb['SW_'+side+tag];bn.use_connect=False;bn.parent=el
   pivot=el.head+d*t
   bn.translate(pivot-bn.head)
   if t<1:bn.tail=bn.head+d.normalized()*.026
 bpy.ops.object.mode_set(mode='OBJECT')
 bpy.context.view_layer.update()
 for ac in bpy.data.actions:
  if ac.name.startswith('SW_Robe_'):continue
  bag=ac.layers[0].strips[0].channelbag(ac.slots[0])
  for side in ('Left','Right'):
   p=a.pose.bones['mixamorig:'+side+'Hand'];hand=p.bone
   start=a.data.bones['mixamorig:'+side+'ForeArm'].head_local.copy()
   axis=(hand.head_local-start).normalized()
   H=hand.matrix_local.to_quaternion()
   cs=sorted([fc for fc in bag.fcurves if fc.data_path==p.path_from_id('rotation_quaternion')],key=lambda f:f.array_index)
   if len(cs)!=4:continue
   take={tag:[] for tag,_,_ in stations}
   for f in range(round(ac.frame_range[1])+1):
    rot=H@Quaternion(tuple(fc.evaluate(f) for fc in cs)).normalized()@H.inverted()
    if rot.w<0:rot.negate()
    tw=Quaternion((rot.w,*(axis*axis.dot(Vector((rot.x,rot.y,rot.z)))))).normalized()
    for tag,t,ratio in stations:
     b=a.data.bones['SW_'+side+tag].matrix_local.to_quaternion()
     q=Quaternion().slerp(tw,ratio) if tag!='WristArc' else tw.slerp(rot,.47)
     q=b.inverted()@q@b
     track=take[tag]
     if track and q.dot(track[-1])<0:q.negate()
     track.append(q)
   for tag,_,_ in stations:
    j=a.pose.bones['SW_'+side+tag]
    for fc in list(bag.fcurves):
     if fc.data_path in (j.path_from_id('rotation_quaternion'),j.path_from_id('location')):bag.fcurves.remove(fc)
    Q=np.asarray([list(q) for q in take[tag]])
    for k,vals in enumerate(Q.T):
     fc=bag.fcurves.new(data_path=j.path_from_id('rotation_quaternion'),index=k)
     fc.keyframe_points.add(count=len(vals))
     fc.keyframe_points.foreach_set('co',np.column_stack([np.arange(len(vals)),vals]).astype('f').ravel())
     fc.keyframe_points.foreach_set('interpolation',np.ones(len(vals),dtype='i'))
     fc.update()
 a.animation_data.action=bpy.data.actions['SW_Cast01'];a.animation_data.action_slot=a.animation_data.action.slots[0];s.frame_set(0)
 (study/'bound.json').write_text(json.dumps(info,indent=1))
 print('WEIGHTS',info,flush=True)
