"""Collect the existing 715 assembly, bind, grip and mechanical reference poses in armature cm."""
import bpy,json,sys,os
from pathlib import Path
import numpy as np
T=Path(__file__).resolve().parent;P=T.parents[1];W=P/'Work'/T.name
S=P/'SourceAssets'
src=S/'DanWesson715PalmClearance20260915/DanWesson715_PalmClearance_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
rig=bpy.data.objects['SK_DW715_Manny']
scene=bpy.context.scene
names=[b.name for b in rig.data.bones]
parents=[b.parent.name if b.parent else '' for b in rig.data.bones]
def cm(x):
    a=np.array(x,dtype='d')
    a[:3,3]*=100.
    return a
def restpose():return np.stack([cm(b.matrix_local)for b in rig.data.bones])
def pose(name):
    a=bpy.data.actions['DW715_'+name]
    rig.animation_data_create()
    rig.animation_data.action=a
    rig.animation_data.action_slot=a.slots[0]
    out=[]
    for f in range(int(a.frame_range[0]),int(a.frame_range[1])+1):
        scene.frame_set(f); bpy.context.view_layer.update()
        out.append(np.stack([cm(rig.pose.bones[n].matrix)for n in names]))
    return np.array(out)
result={'rest':restpose(),'names':names,'parents':parents}
for k in ['idle','aim','fire','equip_charge','aim_fire']:
    if bpy.data.actions.get('DW715_'+k):result[k]=pose(k)
np.savez(W/'target.npz',**result)
# Surface data and exact weight order for contact authoring.
skin=bpy.data.objects['SK_Manny_Arms_Export']
co=[];w=[];tri=[];groups={};count=0
for ob in [skin]+[o for o in rig.children if o.type=='MESH' and o!=skin]:
    geo=ob.data;v=np.array([tuple(v.co)for v in geo.vertices])
    tr=cm(rig.matrix_world.inverted()@ob.matrix_world)
    v=v*100@tr[:3,:3].T+tr[:3,3]
    wt=np.zeros((len(v),len(names)),dtype='f')
    idx={g.index:names.index(g.name) for g in ob.vertex_groups if g.name in names}
    for vx in geo.vertices:
        for g in vx.groups:
            if g.group in idx:wt[vx.index,idx[g.group]]=g.weight
    groups[ob.name]=[count,count+len(v)]
    geo.calc_loop_triangles()
    tri.extend(np.array([tuple(t.vertices)for t in geo.loop_triangles],dtype='i')+count)
    count+=len(v);co.extend(v);w.extend(wt)
np.savez(W/'surface.npz',co=co,w=w,tri=tri,narm=len(skin.data.vertices))
(W/'parts.json').write_text(json.dumps(groups))
