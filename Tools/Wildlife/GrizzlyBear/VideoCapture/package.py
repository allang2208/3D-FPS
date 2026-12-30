from pathlib import Path
import sys,json,numpy as np
base,stage,dest=map(Path,sys.argv[1:4])
with np.load(base/'Rig/BearMotion.npz') as a, np.load(stage/'fit/Reactions.npz') as b:
 np.savez_compressed(dest/'Rig/BearMotion.npz',**dict(a),**dict(b))
meta=json.loads((base/'authoring.json').read_text(encoding='utf8'))
meta.update(version='R4',motion_capture=True,capture='Linchwe/ComfyUI-MoCapAnything-V2',reference='R3 LOD1 + Walk',base_mesh='R2',run_source='R3',uses=['R2','R3'],post_process=True,trial=True)
meta['reaction_clips']=json.loads((stage/'fit/clips.json').read_text(encoding='utf8'))
meta['exported_fbx']=['A_WL_GrizzlyBear_'+x+'.fbx' for x in meta['reaction_clips']]
(dest/'authoring.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
import shutil
shutil.copy2(stage/'fit/clips.json',dest/'Rig/clips.json')
for p in stage.glob('*_tracks.npy'):
    shutil.copy2(p,dest/'Capture'/p.name)
