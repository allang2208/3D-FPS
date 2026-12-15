"""Blender stage: convert the A study to Jason space, smooth the spine and apply
secondary motion without delaying either hand or the frame-300 floor anchor."""
from pathlib import Path
import json
import sys
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'MotionPipeline'))
from retarget_polish_blender import smooth_quaternions, apply_second_order_spring, smooth_array_1d

out=Path(sys.argv[sys.argv.index('--')+1])
take=np.load(out/'NovaA_60.npz')
j=take['joints'][:,:,[0,2,1]]*100.
bpy.context.scene.render.fps=60

def basis(row):
    up=Vector(.58*(row[12]-row[0])+.42*(row[9]-row[0])).normalized()
    across=Vector(row[16]-row[17]).normalized()
    fore=up.cross(across).normalized()
    return Matrix((fore.cross(up),fore,up)).transposed().to_quaternion()

rot=[basis(row) for row in j]
neutral=rot[0].inverted()
def xyzw(q):
    return [q.x,q.y,q.z,q.w]
spine=smooth_quaternions(np.array([xyzw(q@neutral) for q in rot]),5)
neck=apply_second_order_spring(spine,60.,4.1,.79)
smooth=smooth_array_1d(j.reshape(len(j),-1),5).reshape(j.shape)
# No smoothing across the sudden stop of the hand. A short convex combination
# elsewhere removes residual jitters without re-timing the chosen gesture.
smooth[:,[7,8,10,11]]=j[:,[7,8,10,11]]
smooth[278:323,19:22]=j[278:323,19:22]
track=dict(joints=smooth.round(6).tolist(),thorax=spine.tolist(),follow=neck.tolist(),
           fps=60,contact=300,author=bpy.app.version_string)
(out/'NovaA_Jason.json').write_text(json.dumps(track,separators=(',',':')),encoding='utf8')
print('Pavel A 60 Hz master:',out/'NovaA_Jason.json')
