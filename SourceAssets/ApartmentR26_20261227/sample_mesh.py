from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
from collections import Counter
for name in ['Rain/SM_A26_CanePair.fbx','Club/SM_A26_Flywheel.fbx']:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(base/name))
    ob=next(o for o in bpy.context.selected_objects if o.type=='MESH')
    m=ob.data
    for q in m.uv_layers:
        values=[v.uv for v in q.data]
        print(q.name,len(values),min(v.x for v in values),max(v.x for v in values),min(v.y for v in values),max(v.y for v in values),Counter(int(v.x) for v in values).most_common(6))
