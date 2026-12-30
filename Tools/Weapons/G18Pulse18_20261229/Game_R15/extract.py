"""Recover the authored handoff poses of the chosen R9 gesture; retain the two anatomical hands separately."""
from pathlib import Path
import bpy,os,json
import numpy as np
from mathutils import Matrix,Vector
here=Path(__file__).parent.resolve()
lib=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/here.parent.name
for family,s in [('Single','l'),('Left','r')]:
    bpy.ops.wm.open_mainfile(filepath=str(lib/'Game_R9/Motion'/('A_P18_PortFeed_'+family+'.blend')),load_ui=False)
    rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    frames=[]
    for k in range(119):
        bpy.context.scene.frame_set(k)
        data={b.name.lower():b.matrix.copy() for b in rig.pose.bones}
        frames.append([np.array(v) for v in data.values()])
    n=list(data)
    a=np.array(frames)
    np.savez(lib/here.name/(family+'.npz'),frames=a,names=n,rest=np.array([np.array(b.matrix_local) for b in rig.data.bones]))
    root=a[:,n.index('wpn_root')]
    hand=a[:,n.index('hand_'+s)]
    local=np.linalg.inv(root)@hand
    for k in [0,24,48,60,68,77,83,94,106,118]:
        print(family,k, 'gun', (root[k,:3,3]*100).round(2),'hand', (local[k,:3,3]*100).round(2))
