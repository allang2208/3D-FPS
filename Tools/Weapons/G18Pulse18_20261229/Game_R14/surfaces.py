"""Extract the art datums from the approved single-port master for machining the rail."""
import sys, bpy,json
from mathutils import Vector
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from paths import *
bpy.ops.wm.open_mainfile(filepath=str(library/'Game_R9/P18_Port.blend'),load_ui=False)
pieces={}
for o in bpy.context.scene.objects:
    if o.type!='MESH':continue
    box=[o.matrix_world@Vector(c)*1000 for c in o.bound_box]
    a,b=[[round(f(x[i] for x in box),2) for i in range(3)]for f in (min,max)]
    if a[0]<-36 and a[2]<12 and b[2]>-10:
        pieces[o.name]=[o.get('module'),a,b,o.get('finish')]
(WORK/'surfaces.json').write_text(json.dumps(pieces,indent=1))
