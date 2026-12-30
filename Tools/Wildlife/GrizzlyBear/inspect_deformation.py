"""Opt-in Blender diagnostic. Read the saved bear, no pose edits saved to disk."""
from pathlib import Path
import sys
import json
import bpy
import numpy as np

dest=Path(sys.argv[sys.argv.index('--')+1])
src=Path(bpy.data.filepath).parent.parent
rig=np.load(src/'Rig/BearMotion.npz')
names=list(rig['names'])
names[-1]='Body'
arm=bpy.data.objects['Armature']
objects=[bpy.data.objects['GrizzlyBear_Master']]+[bpy.data.objects['SK_GrizzlyBear_LOD'+str(j)] for j in range(3)]
# Sample inside both versions' authored contact windows.
cycles={'Idle':(120,0,None),'Walk':(60,120,[(.04,.253),(.54,.253),(.935,.265),(.434,.264)]),
        'Run':(36,386,[(.923,.063),(.808,.079),(.533,.074),(.677,.071)])}
chains=[(14,13,12,11,10),(19,18,17,16,15),(4,3,2,1,0),(9,8,7,6,5)]
records={'source':str(bpy.data.filepath),'meshes':{},'motions':{}}
regions={}


def coordinates(obj):
    co=np.empty((len(obj.data.vertices),3),'f')
    obj.data.vertices.foreach_get('co',co.ravel())
    return co[:,[0,2,1]]*np.array([1,1,-1],dtype='f')


for obj in objects:
    obj.hide_set(False)
    v=coordinates(obj)
    w=np.zeros((len(v),41),'f')
    ids=[names.index(x.name) for x in obj.vertex_groups]
    for p in obj.data.vertices:
        for q in p.groups:
            w[p.index,ids[q.group]]=q.weight
    masks=[]
    r={'shoulder_cm':float(v[(v[:,2]>6)&(v[:,2]<47),1].max()),'missing_weights':int(sum(w.sum(1)<.99)),
       'pad_shank_mean_pct':[],'pad_min_distal_weight_pct':[],'actions':{}}
    for i,chain in enumerate(chains):
        sel=(v[:,1]<7.5)&(v[:,0]*(1 if i%2==0 else -1)>10)&(v[:,2]*(1 if i<2 else -1)>10)
        r['pad_shank_mean_pct'].append(round(float(w[sel,chain[1]].mean())*100,3))
        r['pad_min_distal_weight_pct'].append(round(float(w[sel][:,chain[-3:]].sum(1).min())*100,3))
        masks.append(np.flatnonzero(sel))
    regions[obj.name]=masks
    records['meshes'][obj.name]=r


for role,(length,stride,windows) in cycles.items():
    action=bpy.data.actions['A_WL_GrizzlyBear_'+role]
    arm.animation_data.action=action
    arm.animation_data.action_slot=action.slots[0]
    tracks={obj.name:[] for obj in objects}
    poses=[]
    for k in range(length+1):
        bpy.context.scene.frame_set(k)
        dep=bpy.context.evaluated_depsgraph_get()
        evaluated=arm.evaluated_get(dep)
        poses.append([list(evaluated.pose.bones[n].matrix_basis.to_quaternion()) for n in names[:20]])
        if k==length:
            break
        for obj in objects:
            v=coordinates(obj.evaluated_get(dep))
            tracks[obj.name].append([(float(v[sel,1].min()),*v[sel].mean(0).tolist()) for sel in regions[obj.name]])
    q=np.array(poses)
    q=q/np.linalg.norm(q,axis=2,keepdims=True)
    def angle(a,b):
        return 2*np.degrees(np.arccos(np.clip(np.abs((a*b).sum(-1)),0,1)))
    step=angle(q[1:],q[:-1])
    j,i=np.unravel_index(np.argmax(step),step.shape)
    records['motions'][role]={'intervals':length,'peak_deg_frame':float(step[j,i]),'bone':str(names[i]),
                              'from_frame':int(j),'peak_per_leg_bone':dict(zip(map(str,names[:20]),step.max(0).tolist())),
                              'wrap_error_deg':float(angle(q[0],q[-1]).max())}
    for obj in objects:
        pts=np.array(tracks[obj.name])
        y=[]; slip=[]
        for i in range(4):
            on=np.ones(length,dtype=bool)
            if windows:
                phase,width=windows[i]
                on=np.abs((np.arange(length)/length-phase+.5)%1-.5)<=width
            y.extend(pts[on,i,0].tolist())
            delta=np.roll(pts[:,i,1:],-1,axis=0)-pts[:,i,1:]+np.array([0.,0.,stride/length])
            slip.extend(np.linalg.norm(delta[on&np.roll(on,-1)],axis=1).tolist())
        records['meshes'][obj.name]['actions'][role]={
            'min_pad_height_cm':min(y),'max_pad_height_cm':max(y),
            'max_compensated_pad_step_cm':max(slip),'all_frames_min_cm':float(pts[:,:,0].min())}
    print(role,round(float(step.max()),3),records['meshes'][objects[0].name]['actions'][role],flush=True)
dest.parent.mkdir(exist_ok=True,parents=True)
dest.write_text(json.dumps(records,indent=2),encoding='utf-8')
