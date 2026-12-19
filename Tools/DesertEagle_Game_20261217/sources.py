"""Read local authoring inputs used to register R12 to the existing pistol rig."""
from pathlib import Path
import bpy,json,numpy as np
from mathutils import Matrix
here=Path(__file__).resolve().parent;project=here.parents[1]
out=project/'Work'/here.name
src=project/'SourceAssets/PitViper2011Integration20261002'
for side in ('single','r','l'):
    folder=src/('Single' if side=='single' else 'Dual/'+side)
    file=folder/('PitViper2011_'+side+'_Editable.blend')
    bpy.ops.wm.open_mainfile(filepath=str(file))
    r=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE' and 'WPN_root' in o.data.bones)
    s=bpy.context.scene
    key='PitViper2011Auth_'+side+'_'
    print('RIG',r.name,'units',s.unit_settings.scale_length,'scale',r.scale[:],s.render.fps,flush=True)
    print([a.name[len(key):] for a in bpy.data.actions if a.name.startswith(key)])
    if side=='single':
        print('NAMES',' '.join(b.name for b in r.data.bones))
    names=[b.name for b in r.data.bones]
    m=lambda q:np.asarray(q,dtype='d')
    rest=np.array([m(b.matrix_local) for b in r.data.bones])
    parent=[b.parent.name if b.parent else '' for b in r.data.bones]
    data=dict(names=names,rest=rest,parents=parent,world=m(r.matrix_world))
    for a in list(bpy.data.actions):
        if not a.name.startswith(key):continue
        clip=a.name[len(key):]
        if side=='single' and clip not in ('idle','sprint','aim','quickcombat','quickcombat_empty'):continue
        r.animation_data_create()
        r.animation_data.action=a;r.animation_data.action_slot=a.slots[0]
        frames=[];n=int(round(a.frame_range[1]))
        for j in range(n+1):
            s.frame_set(j)
            frames.append([m(r.pose.bones[b].matrix) for b in names])
        data[clip]=np.array(frames)
        if clip=='idle':
            for b in ['hand_r','hand_l','WPN_root','WPN_RearSight','WPN_FrontSight','WPN_SOCKET_Muzzle']:
                if b in names:print(b,frames[0][names.index(b)].round(3).tolist() if b=='WPN_root' else frames[0][names.index(b)][:3,3].round(3).tolist())
    np.savez(out/(side+'.npz'),**data)
