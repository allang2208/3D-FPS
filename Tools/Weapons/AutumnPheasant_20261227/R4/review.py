import bpy,sys,json,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
import studio
studio.scene=bpy.context.scene
studio.work=WORK;studio.master=MASTER;studio.review=REVIEW
# Use the established Blender geometry, LOD and motion checks with the current asset.
uv={}
for ob in studio.scene.objects:
    if ob.type=='MESH' and ob.get('joint'):
        t=np.empty((len(ob.data.loops),2),'f');ob.data.uv_layers.active.data.foreach_get('uv',t.ravel())
        uv[ob.name]=t.reshape(-1,3,2)
for i in range(3):
    np.save(WORK/f'layout{i}.npy', np.vstack([uv[ob.name] for ob in studio.scene.objects if ob.get('sheet',-1)==i]))
import hostproof
import proof
