"""Load the existing game art and separate grip in one visual reference space."""
import bpy,sys,json
from pathlib import Path
from mathutils import Vector
src,dest,out=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
def loadbody():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = json.loads((src/'layout.json').read_text(encoding='utf-8'))['parts']
    with bpy.data.libraries.load(str(src/'Wrapped.blend'),link=False) as (original,selected):
        selected.objects = [name for name in original.objects if name in parts]
    body=list(selected.objects)
    for ob in body:bpy.context.scene.collection.objects.link(ob)
    with bpy.data.libraries.load(str(src/'Export/Rigs/PitViper_V2_single.blend'),link=False) as (a,b):
        b.armatures=a.armatures[:1]
    root=b.armatures[0].bones['WPN_root'].matrix_local.inverted()
    with bpy.data.libraries.load(str(src/'Export/Grips/SM_PitViper2011_VipViperGrip.blend'),link=False) as (a,b):
        b.objects=['SM_PitViper2011_VipViperGrip']
    grip=b.objects[0]
    bpy.context.scene.collection.objects.link(grip)
    from mathutils import Matrix
    grip.data.transform(Matrix.Scale(1000,4)@root)
    grip.matrix_world=Matrix.Identity(4)
    bpy.context.view_layer.update()
    pts=[ob.matrix_world@Vector(v) for ob in body for v in ob.bound_box]
    lo,hi = (Vector(fn(p[i] for p in pts) for i in range(3)) for fn in [min,max])
    return body,grip,parts,(lo+hi)*.5,hi-lo
if __name__=='__main__':
    body,grip,parts,mid,span=loadbody()
    print('PV2ART',mid,span)
    for o in body+[grip]:
        if len(o.name.split(' / '))<=2:
            pts=[o.matrix_world@Vector(v) for v in o.bound_box]
            print('PV2ART',o.name,' '.join(str([round(fn(p[i] for p in pts),2) for i in range(3)]) for fn in (min,max)))
    for ob in [bpy.data.objects['PV2 / Slide and sights'],bpy.data.objects['PV2 / Chassis'],grip]:
        print('PV2ART',ob.name,[(z,[round(ob.ray_cast(Vector((50,y,z)),Vector((-1,0,0)))[1].x,2) for y in vals]) for z,vals in ([(k,[-54,-30,-15,0,5,9,12]) for k in [27,24,21,18,14,10,8]] if ob!=grip else [(k,[22,30,40,50,60,70]) for k in [-22,-50,-80,-100]])])
