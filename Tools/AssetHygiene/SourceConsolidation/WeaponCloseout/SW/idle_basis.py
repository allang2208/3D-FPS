"""Read the editable V5 armature transform basis in a clean work copy, without using Work-era probes."""
import bpy,sys,json,hashlib,os
import numpy as np
from pathlib import Path
root=Path.cwd().resolve()
config=Path(sys.argv[-1])
target=root/'v5_controls.json'
def need(ok,msg):
    if not ok:raise RuntimeError(str(msg))
need(config.resolve()==config and config.is_relative_to(root),config)
bpy.ops.wm.open_mainfile(filepath=str(config),load_ui=False,use_scripts=False)
need(not bpy.data.libraries,'external library')
scene=bpy.context.scene
s={"range":[scene.frame_start,scene.frame_end],"fps":scene.render.fps/scene.render.fps_base,
    "rigs":{o.name:{'bones':len(o.data.bones),'action':o.animation_data.action.name if o.animation_data and o.animation_data.action else None,'first_bones':[b.name for b in list(o.data.bones)[:20]]}for o in scene.objects if o.type=='ARMATURE'},
    "actions":{a.name:list(a.frame_range)for a in bpy.data.actions},
    "mesh_names":[o.name for o in scene.objects if o.type=='MESH']}
rig=next(o for o in scene.objects if o.type=='ARMATURE')
blade=next(o for o in scene.objects if o.name.startswith('FSG_Blade_'))
scene.frame_set(0)
s['blade']=[list(row)for row in blade.matrix_world]
s['wpn']=[list(row)for row in rig.matrix_world@rig.pose.bones['WPN_root'].matrix]
s['blade_contacts']={k:list((blade.matrix_world.inverted()@rig.matrix_world@rig.pose.bones[k].matrix).translation) for k in ['hand_l','hand_r']}
s['external']=[(i.name,i.filepath)for i in bpy.data.images if i.source=='FILE' and not i.packed_file]
with target.open('x',encoding='utf8')as f:json.dump(s,f,indent=1)
