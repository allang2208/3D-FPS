"""V5, original Belltail rig. Blender only for donor sampling and FBX, standalone Python for the motion solve."""
import sys, os, json, hashlib
from pathlib import Path

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'V2')]
import paths
DATA=paths.DATA
BATCH='Motion_V5_Phase1_20261229'
DEST=paths.BASE/BATCH
OUT=paths.RECEIPT.parent/BATCH
STUDIO=DEST/'Rig/Belltail_Flow_V5.blend'
SAMPLES=DEST/'Samples'
CLIPS=DEST/'FBX/Animations'
PREV=paths.BASE/'Motion_V3_20261224'/'Samples'
REF=SAMPLES/'chest_reference.npz'
PREFIX='A_BT5_'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):
    p.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf8')
def reference():
    import bpy,numpy as np
    root=paths.BASE.parent/'ChestSerpentMimic'
    record={}
    sample={}
    # Extract only motion phrases. Never copy bind matrices, animation actions or meshes between species.
    for ver,name in [('V9','Idle'),('V9','Slither'),('Bite_R2','JawBite')]:
        path=root/(ver+'_20261219')/'Exports/Animations'/('A_ChestSerpent_'+name+'.fbx')
        scene=bpy.context.scene
        scene.render.fps=60
        scene.unit_settings.system='METRIC'
        scene.unit_settings.scale_length=.01
        before=set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(path),use_anim=True,anim_offset=0.,use_custom_normals=False)
        arm=next(o for o in bpy.data.objects if o.type=='ARMATURE' and o not in before)
        bones=['chest_lower','neck_03','body_07','tail_06']
        first,last=map(round,arm.animation_data.action.frame_range)
        xyz=[]
        for f in range(first,last+1):
            scene.frame_set(f)
            xyz.append([(arm.matrix_world@arm.pose.bones[k].head)[:] for k in bones])
        sample[name]=np.array(xyz)
        record[name]=dict(file=path.relative_to(paths.BASE.parent).as_posix(),hash=sha(path),times=[first,last],bones=bones)
    np.savez(REF,**sample)
    save(OUT/'references.json',record)
    print('V5 source motion',REF,flush=True)
def export():
    import blender_io as io
    io.SAMPLES=SAMPLES
    io.CLIPS=CLIPS
    io.ANIMS=STUDIO
    io.PREFIX=PREFIX
    io.export()
    exported=[STUDIO,CLIPS/paths.CONTRACT,*sorted(CLIPS.glob('A_BT5_*.fbx'))]
    save(OUT/'exports.json',dict(batch=BATCH,rig=str(paths.RIG),files={p.relative_to(DEST).as_posix():sha(p) for p in exported},
      tools={p.name:sha(p) for p in [Path(__file__),HERE/'flow.py',HERE.parent/'V2'/'blender_io.py',HERE.parent/'V2'/'solve.py']}))
if __name__=='__main__':
    mode=sys.argv[-1]
    for folder in (SAMPLES,CLIPS,STUDIO.parent,OUT):
        folder.mkdir(exist_ok=True,parents=True)
    if mode=='reference':reference()
    elif mode=='bake':
        os.environ['NUMBA_CACHE_DIR']=str(OUT/'NumbaCache')
        import flow
        flow.bake()
    elif mode=='export':export()
    else:raise ValueError(mode)
