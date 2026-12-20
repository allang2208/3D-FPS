"""Compare the visible skinned centreline, support and measured coffer clearance."""
from pathlib import Path
import bpy,numpy as np,json,sys
from mathutils import Vector
s=bpy.context.scene
arm=bpy.data.objects['SK_ChestSerpentMimic_Armature']
obj=bpy.data.objects['SK_ChestSerpentMimic']
action=bpy.data.actions['A_ChestSerpent_GroundSlam']
arm.animation_data.action=action
arm.animation_data.action_slot=action.slots[0]
arm.data.pose_position='POSE'
vrows={}
for p in obj.data.polygons:
    if p.material_index==1 and len(p.vertices)==4:
        for i in p.loop_indices:
            uv=obj.data.uv_layers.active.data[i].uv
            if uv.y>=0:
                vrows.setdefault(round(uv.y,5),set()).add(obj.data.loops[i].vertex_index)
rows=[sorted(vrows[k]) for k in sorted(vrows) if len(vrows[k])==64]
rings=np.asarray(rows)
vs=np.empty(len(obj.data.vertices)*3,'f')
g=obj.vertex_groups['chest_lower'].index
box=np.array([v.index for v in obj.data.vertices if v.co.y<-37 and any(w.group==g and w.weight>.9 for w in v.groups)])
obj.data.vertices.foreach_get('co',vs)
rest=vs.reshape(-1,3)[rings].mean(axis=1)
L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(rest,axis=0),axis=1))]
# Down from the neck: the seam between body_01 and neck_01 lies at s = 0.27.
k=np.argmin(np.linalg.norm(rest-np.array([0,27,19.8]),axis=1))
sel=np.arange(k-28,k+50,5)
dg=bpy.context.evaluated_depsgraph_get()
data=[]
for fr in range(100):
    s.frame_set(fr)
    ob=obj.evaluated_get(dg)
    ob.data.vertices.foreach_get('co',vs)
    xyz=vs.reshape(-1,3)
    pts=xyz[rings].mean(axis=1)
    span=pts[k-23:k+29]
    line=span[-1]-span[0]
    err=np.linalg.norm(np.cross(span-span[0],line/np.linalg.norm(line)),axis=1)
    dif=np.diff(pts[sel],axis=0)
    a=np.degrees(np.arctan2(-dif[:,2],dif[:,1]))
    mids=xyz[rings[k-28:k+54]]
    data.append(dict(frame=fr,chest_base=float(xyz[box,2].min()),mid_offset=float(err.max()),axis=pts[sel].tolist(),
                     minZ=float(mids[:,:,2].min()),tail=pts[-1].tolist(),body=pts[k].tolist(),slopes=a.tolist(),
                     chest=list(arm.pose.bones['chest_lower'].head)))
out=Path(sys.argv[-1])
out.write_text(json.dumps(data))
print('rings',len(rows),'base',k,'span',L[k+28]-L[k-23])
for i in [0,10,19,26,31,37,42,45,47,48,54,65,77,86,99]:
    d=data[i]
    print(i,'floor,offset,box',np.round([d['minZ'],d['mid_offset'],d['chest_base']],1),'pitch',np.rint(d['slopes']).astype(int), 'tail',np.rint(d['tail']).astype(int))
