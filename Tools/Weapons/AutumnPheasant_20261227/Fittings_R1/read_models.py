import bpy,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loc import *
from mathutils import Vector
def collect(k):
    bpy.ops.wm.open_mainfile(filepath=str(source(k)),load_ui=False)
    sc=bpy.context.scene
    ob=[]
    for o in sc.objects:
        if o.type not in ('MESH','EMPTY','ARMATURE','CAMERA'):continue
        vs=[o.matrix_world@Vector(c) for c in o.bound_box] if o.type=='MESH' else [o.matrix_world.translation]
        bb=[[round(fun(v[i] for v in vs)*1000,3) for i in range(3)] for fun in (min,max)]
        ob.append([o.name,o.type,len(o.data.vertices) if o.type=='MESH' else 0,bb,o.hide_render,[m.name for m in o.data.materials if m] if o.type=='MESH' else [],[c.name for c in o.users_collection],o.parent.name if o.parent else None])
    imgs=[(i.name,i.filepath,bool(i.packed_file)) for i in bpy.data.images if i.source=='FILE']
    dump(WORK/(k+'.json'),dict(objects=ob,images=imgs,units=sc.unit_settings.scale_length,render=sc.render.engine))
for k in args() or ['base','motion']+list(SOURCES):collect(k)
