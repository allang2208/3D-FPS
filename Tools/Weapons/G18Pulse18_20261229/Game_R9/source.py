"""Locate the original launcher housing, optical stacks and atlas swatches."""
from pathlib import Path
import bpy,sys,json
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
bpy.ops.wm.open_mainfile(filepath=str(model/'P18_Finish.blend'),load_ui=False)
d={}
for ob in bpy.context.scene.objects:
    if ob.type!='MESH' or ob.get('module')!='13_Sensor':continue
    pts=[ob.matrix_world@Vector(c)*100 for c in ob.bound_box]
    lo=[round(min(p[i] for p in pts),4) for i in range(3)]
    hi=[round(max(p[i] for p in pts),4) for i in range(3)]
    d[ob.name]={'min':lo,'max':hi,'finish':ob.get('finish'),'bone':ob.get('bone')}
    if lo[0]<-12.99 or (lo[0]<-10.0 and lo[1]<0<hi[1]):print(ob.name,lo,hi,ob.get('finish'),ob.get('bone'))
(DEST/'source.json').write_text(json.dumps(d,indent=2))
