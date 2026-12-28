"""Collect the fitted accessory surfaces in the native UE game frame."""
from pathlib import Path
import bpy,sys,numpy as np,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from apg import *
text=(PROJECT/'Tools/Super90_MW22_20261222/solve_all4_super90_grips.py').read_text(encoding='utf-8')
paths=dict(re.findall(r'"([A-Z0-9]+)":\s+SRC / "([^"]+_LOD0.fbx)"',text))
data={}
for key,file in paths.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(ART/file))
    o=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    p=np.empty(len(o.data.vertices)*3,'f');o.data.vertices.foreach_get('co',p)
    M=np.array(o.matrix_world)
    v=(p.reshape(-1,3)@M[:3,:3].T+M[:3,3])*[100,-100,100]
    data[key]=v
    low=v[v[:,2]<v[:,2].min()+2.2]
    print('SEAT',key,v.min(0).round(3),v.max(0).round(3),'bottom',((low.min(0)+low.max(0))*.5).round(3),flush=True)
    for band in [0,.3,.6,1,1.5]:
        a=v[v[:,2]>=v[:,2].max()-band-.005]
        print('BAND',band,len(a),a.min(0).round(2),a.max(0).round(2))
np.savez_compressed(OUT/'donor_vertices.npz',**data)
write(OUT/'models.json',paths)
