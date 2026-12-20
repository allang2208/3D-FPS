"""Read LOD0 from the three source families named in the current weapon package import records."""
from pathlib import Path
import sys,bpy,numpy as np
out,w,base=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
# Optional authoring-source comparison. Keep these separate from rendered LOD0.
w=w/'SourceComparison'
w.mkdir(exist_ok=True)
root=Path(__file__).resolve().parents[3]
for i,suffix in enumerate(['','_em_rail','_amethyst_energy']):
    for side in (1,2):
        key=f'A762{suffix}_{side}'
        files={'red':base/f'RedLaser_20261219/Game_R4/Fitted/SM_RL01_{key}_LOD0.fbx','gold':base/f'SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/FBX/{key}/SM_BL01_{key}_LOD0.fbx','light':root/f'SourceAssets/DualTactical20261008/FitReview/Repaired/A762-flashlight-{side}.fbx'}
        for tag,fn in files.items():
            if tag=='light' and i:continue
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.fbx(filepath=str(fn),use_anim=False)
            V=[];F=[];offset=0
            for ob in bpy.context.scene.objects:
                if ob.type!='MESH':continue
                me=ob.data;me.calc_loop_triangles()
                v=np.empty(3*len(me.vertices),'f');f=np.empty(3*len(me.loop_triangles),'i')
                me.vertices.foreach_get('co',v);me.loop_triangles.foreach_get('vertices',f)
                m=np.array(ob.matrix_world)
                p=(v.reshape(-1,3)@m[:3,:3].T+m[:3,3])*1000
                V.append(p);F.append(f.reshape(-1,3)+offset);offset+=len(p)
            v=np.vstack(V);f=np.vstack(F)
            print(key,tag,len(f),v.min(0).round(2),v.max(0).round(2),flush=True)
            np.savez(w/f'{tag}_{i}_{side}.npz',p=v,f=f)
