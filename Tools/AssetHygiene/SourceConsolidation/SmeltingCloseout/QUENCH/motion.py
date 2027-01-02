"""Compare every key and active action after baking; never modify either scene."""
from pathlib import Path
import bpy, hashlib, json, sys, numpy as np
here = Path(__file__).resolve().parent

def snapshot(path):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    scene=bpy.context.scene
    markers={m.name:m.frame for m in scene.timeline_markers}
    if (scene.frame_start,scene.frame_end,scene.render.fps)!=(0,580,100):raise ValueError(markers)
    curves={}
    for obj in [*scene.objects,scene.camera.data]:
        if not obj.animation_data or not obj.animation_data.action:continue
        action=obj.animation_data.action
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        key=(obj.id_type,obj.name,fc.data_path,fc.array_index)
                        if key in curves:raise ValueError(key)
                        points=fc.keyframe_points
                        xy=np.empty(2*len(points),np.float32)
                        points.foreach_get('co',xy)
                        curves[key]=xy
    return markers,curves

markers,a=snapshot(here/'approved.blend')
events,b=snapshot(here/'baked.blend')
if markers!=events or markers.get('Immersed steam')!=215 or markers.get('Return')!=580: raise ValueError(events)
if a.keys()!=b.keys() or not a:raise ValueError((set(a)-set(b),set(b)-set(a)))
report={}
for key,values in a.items():
    name=key[0]+'/'+key[1]
    item=report.setdefault(name,dict(channels=0,keys=0,maxError=0,exact=0))
    rebuilt=b[key]
    if not np.array_equal(values[::2],rebuilt[::2]):raise ValueError(key)
    err=float(np.max(abs(values-rebuilt)))
    item['maxError']=max(err,item['maxError'])
    item['channels']+=1
    item['keys']+=len(values)//2
    item['exact']+=int(np.array_equal(values,rebuilt))
    if not np.isfinite(err) or err>1e-5:raise ValueError((key,err))
if not {'OBJECT/V7_M4_NativeForge','OBJECT/SM_ForgeTongs','OBJECT/SM_ForgeHammer','OBJECT/QuenchCamera','CAMERA/QuenchCamera'}.issubset(report):raise ValueError(report)
with (here/'compared.json').open('x',encoding='utf8')as f:
    json.dump(dict(frames=[0,580],fps=100,markers=markers,objects=report),f,indent=2)
print(report)
