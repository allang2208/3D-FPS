from pathlib import Path
import bpy,sys,json,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
for ob in bpy.context.scene.objects:
 print(ob.name,ob.type,ob.matrix_world.translation[:],ob.scale[:])
 if ob.type=='MESH':
    print(len(ob.data.vertices),[m.name for m in ob.data.materials],[uv.name for uv in ob.data.uv_layers],ob.data.uv_layers.active.name)
    print([g.name for g in ob.vertex_groups][:26])
    print([m.name for m in ob.modifiers])
 if ob.type=='ARMATURE':
    print('rig',len(ob.pose.bones))
    for b in ['hand_l','index_01_l','upperarm_l','clavicle_r']:
        print(b,(ob.matrix_world@ob.data.bones[b].matrix_local))
for im in bpy.data.images:
 print(im.name,im.packed_file is not None,im.filepath[:100])
