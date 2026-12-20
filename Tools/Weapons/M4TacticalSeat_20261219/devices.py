"""Read production FBXs for the mounted laser versions, including all surface-mounted child parts."""
import bpy,sys,json,numpy as np
from pathlib import Path
from mathutils import Vector
root,work=[Path(v).resolve() for v in sys.argv[sys.argv.index('--')+1:]]
for prefix,folder in [('RL01',root/'RedLaser_20261219/Game_R4/Fitted'),('BL01',root/'SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/FBX')]:
    for body,opt in enumerate(['','_frost_arcane','_energy_accelerator']):
        for side in [1,2]:
            key=f'M4A1{opt}_{side}'
            filename=f'SM_{prefix}_{key}_LOD0.fbx'
            src=folder/filename if prefix=='RL01' else folder/key/filename
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.fbx(filepath=str(src),use_anim=False)
            o=next(o for o in bpy.context.scene.objects if o.type=='MESH')
            me=o.data;me.calc_loop_triangles()
            v=np.array([tuple((o.matrix_world@p.co)*1000) for p in me.vertices])
            f=np.array([tuple(t.vertices) for t in me.loop_triangles])
            np.savez(work/f'{prefix}_{body}_{side}.npz',p=v,f=f)
            print(key,prefix,v.min(0).round(2),v.max(0).round(2))
