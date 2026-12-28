"""Use R2's animation, attachment and FBX handoff unchanged, substituting only the revised body."""
import os,sys,bpy
from pathlib import Path
here=Path(__file__).resolve().parent
r2=here.parent/'Game_R2'
sys.path.insert(0,str(r2))
out=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons'/here.parent.name/here.name
variant='F'
dest=out/variant
out=dest
def save(name):
    bpy.ops.wm.save_as_mainfile(filepath=str(out/('DE50_Ferro_'+name+'.blend')),compress=True,relative_remap=True)
bpy.ops.wm.open_mainfile(filepath=str(dest/'DE50_Ferro_MKIV.blend'))
bpy.context.preferences.filepaths.save_version=0
arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
# Starts after R2 repair and the three attachment morphs, already stored in our source.
from repair import batch
batch(arm,save)
import env
env.out=out
import runpy
runpy.run_path(str(r2/'dual.py'),run_name='__main__')
runpy.run_path(str(r2/'rigs.py'),init_globals={'FERRO_OUTPUT':out},run_name='__main__')
