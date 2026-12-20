"""Read authored dual-revolver wrist and cylinder keys to locate discontinuities."""
from pathlib import Path
import bpy,json,numpy as np
tool=Path(__file__).resolve().parent;project=tool.parents[1];job=project/'Work'/tool.name
root=project/'SourceAssets/PistolDualWield20260914/RevolverReloadFlickV6/DW715'
for hand in 'rl':
    bpy.ops.wm.open_mainfile(filepath=str(root/hand/f'DW715_{hand}_Dual_Editable.blend'),load_ui=False)
    sc=bpy.context.scene
    print('SOURCE',hand,sc.render.fps,[(x.name,x.type)for x in sc.objects if x.type=='ARMATURE'],[x.name for x in bpy.data.actions if ('single_0_1' in x.name or 'speed_0' in x.name)][:6],flush=True)
    rig=next(x for x in sc.objects if x.type=='ARMATURE' and 'WPN_root' in x.pose.bones)
    ans={}
    for act in bpy.data.actions:
        if 'single_' not in act.name and 'speed_0' not in act.name:continue
        if not act.slots:continue
        rig.animation_data_create();rig.animation_data.action=act;rig.animation_data.action_slot=act.slots[0]
        frames=[]
        for frame in range(round(act.frame_range[0]),round(act.frame_range[1])+1):
            sc.frame_set(frame)
            frames.append(np.array([np.array(rig.pose.bones[n].matrix) for n in ('WPN_root','WPN_Crane','WPN_Cylinder','hand_'+hand,'lowerarm_'+hand,'WPN_Loader')],dtype='f'))
        ans[act.name]=np.array(frames)
        if 'single_0_1' in act.name or 'speed_0' in act.name:
            np.savez(job/('early_'+hand+'.npz'),**ans)
    np.savez(job/('dual_'+hand+'.npz'),fps=sc.render.fps,**ans)
    print('TAKES',len(ans),flush=True)
