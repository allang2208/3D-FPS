from pathlib import Path
import bpy,numpy as np,json
tool=Path(__file__).resolve().parent
project=tool.parents[1]; job=project/'Work'/tool.name
src=project/'SourceAssets/G18Integration20260929'
for s in ['single','l','r']:
    folder=src/('Single' if s=='single' else 'Dual/'+s)
    bpy.ops.wm.open_mainfile(filepath=str(folder/f'G18_{s}_Editable.blend'),load_ui=False)
    rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    print(s,rig.name,[(o.name,len(o.data.vertices))for o in bpy.context.scene.objects if o.type=='MESH'],flush=True)
    names=[b.name for b in rig.data.bones]
    parents=[b.parent.name if b.parent else '' for b in rig.data.bones]
    rest=np.array([b.matrix_local for b in rig.data.bones]);rest[:,:3,3]*=100
    d=dict(names=names,parents=parents,rest=rest)
    for label in ('idle','aim','idle_empty','quickcombat','quickcombat_left'):
        a=bpy.data.actions.get(f'G18Auth_{s}_'+label)
        if not a:continue
        rig.animation_data.action=a;rig.animation_data.action_slot=a.slots[0]
        sc=bpy.context.scene
        out=[]
        for frame in (range(0,int(round(a.frame_range[1]))+1) if label.startswith('quick') else [0]):
            sc.frame_set(frame);bpy.context.view_layer.update()
            out.append(np.array([rig.pose.bones[n].matrix for n in names]))
        t=np.array(out);t[:,:,:3,3]*=100;d[label]=t
    np.savez(job/f'rig_{s}.npz',**d)
    print('rig',len(names),list(d),flush=True)
