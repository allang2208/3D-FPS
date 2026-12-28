from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from layout import *
bpy.ops.wm.open_mainfile(filepath=str(BASE),load_ui=False)
for o in bpy.context.scene.objects:
    if o.type!='MESH' or o.hide_render or not o.visible_get():continue
    b=[o.matrix_world@v.co for v in o.data.vertices]
    print(o.name,len(b),o.get('joint'),[tuple(round(f(v[i] for v in b)*1000,1) for f in [min,max]) for i in (0,1,2)],[m.name for m in o.data.materials][:3] if o.name[:2] in ('01','02','03') else '')
