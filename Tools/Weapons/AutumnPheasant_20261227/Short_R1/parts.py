import sys,bpy,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base725 import *
bpy.ops.wm.open_mainfile(filepath=str(ART/'R6'/'AutumnPheasant.blend'))
for o in bpy.context.scene.objects:
    if o.type=='MESH' and o.get('joint') and min(v.co.x for v in o.data.vertices)<-.29:
        print(o.name,o.get('joint'), len(o.data.vertices),round(min(v.co.x for v in o.data.vertices),4),round(max(v.co.x for v in o.data.vertices),4))
bpy.ops.wm.open_mainfile(filepath=str(ART/'Game_R1'/'Source'/'SK_725_Manny.blend'))
for o in bpy.context.scene.objects:
    if o.type=='MESH':print(o.name,len(o.data.vertices),[g.name for g in o.vertex_groups if 'barrel' in g.name],len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0)
