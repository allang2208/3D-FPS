"""Sample the accepted V5 author actions in the original scene, including half-frames."""
from pathlib import Path
import hashlib, json, bpy, numpy as np
here=Path(__file__).resolve().parent
project=here.parents[1];job=project/'Work'/here.name
donor=project/'SourceAssets/PistolDualWield20260914/SprintSmoothV5/M1911'
takes={}
for side in ('r','l'):
    source=donor/side/('M1911_'+side+'_Dual_Editable.blend')
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    rig=next(ob for ob in bpy.context.scene.objects if ob.type=='ARMATURE' and ob.animation_data and ob.animation_data.action and ob.animation_data.action.name.startswith('Dual_M1911_'+side+'_') and ob.pose.bones.get('WPN_root'))
    rig.data.pose_position='POSE'
    scene=bpy.context.scene
    names=[bone.name for bone in rig.pose.bones]
    rest=np.array([bone.bone.matrix_local for bone in rig.pose.bones])
    rest[:,:3,3]*=100.
    streams={}
    for kind in ('sprint','sprint_empty'):
        act=bpy.data.actions['Dual_M1911_'+side+'_'+kind]
        ad=rig.animation_data_create()
        ad.action=act;ad.action_slot=act.slots[0]
        frames=np.arange(121)*.5
        poses=[]
        for f in frames:
            scene.frame_set(int(f),subframe=float(f%1))
            bpy.context.view_layer.update()
            poses.append(np.array([b.matrix for b in rig.pose.bones]))
        seq=np.stack(poses)
        seq[:,:,:3,3]*=100.
        streams[kind]=seq
        print('V5',side,kind,'frames',len(poses),'root cm',seq[0,names.index('WPN_root'),:3,3],flush=True)
    with source.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    takes[side]=dict(author=source.relative_to(project).as_posix(),source_sha256=sha,hz=120,span=1.0)
    np.savez(job/(side+'_source.npz'),names=names,rest=rest,**streams)
(job/'donors.json').write_text(json.dumps(takes,indent=2))
