"""Compare the complete DCC timing tracks, without rendering or saving the checked projects."""
import bpy, numpy as np, json,sys,hashlib
from pathlib import Path
from mathutils import Vector,Matrix
here=Path(__file__).resolve().parent
def require(ok,why):
    if not ok:raise ValueError(why)
def snapshot(file):
    bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False,use_scripts=False)
    sc=bpy.context.scene
    frames=[sc.frame_start,sc.frame_end,sc.render.fps]
    markers={v.name:v.frame for v in sc.timeline_markers}
    require(frames==[0,73,100],frames)
    curves={}
    for name in ('SM_ForgeHammer','SM_ForgeTongs','V7_M4_NativeForge'):
        obj=sc.objects[name]
        action=obj.animation_data.action
        for layer in action.layers:
            for strip in layer.strips:
                for channels in strip.channelbags:
                    for curve in channels.fcurves:
                        key=(name,curve.data_path,curve.array_index)
                        require(key not in curves,key)
                        arr=np.empty(2*len(curve.keyframe_points),np.float32)
                        curve.keyframe_points.foreach_get('co',arr)
                        require(len(arr)==148 and np.isfinite(arr).all(),key)
                        curves[key]=arr
    # Convert the hammer's and tongs' authored UE contact anchors to station centimetres.
    coords={}
    mirror=Matrix.Diagonal((1,-1,1,1))
    for i in [25,29]:
        sc.frame_set(i)
        for label,p in [('SM_ForgeHammer',(6.8,0,21.)),('SM_ForgeTongs',(0.,0.,25.4))]:
            t=mirror@sc.objects[label].matrix_world@mirror
            point=t@(Vector(p)*.01)
            coords[f'{label}/{i}']=[x*100 for x in point]
    return frames,markers,curves,coords
ref,gem,a,ca=snapshot(here/'approved.blend')
fresh,events,b,cb=snapshot(here/'baked.blend')
require(ref==fresh and gem==events and a.keys()==b.keys() and len(a)>14,(ref,events,gem,len(a),len(b)))
require(gem.get('CONTACT score + sound + sparks')==25 and gem.get('Ready')==73,events)
summary={}
for key,src in a.items():
    obj=summary.setdefault(key[0],dict(channels=0,keys=0,maxError=0,exact=0))
    prod=b[key]
    require(np.array_equal(src[::2],prod[::2]),key)
    err=float(np.max(abs(src-prod)))
    obj['channels']+=1
    obj['keys']+=len(src)//2
    obj['maxError']=max(obj['maxError'],err)
    obj['exact']+=int(np.array_equal(src,prod))
for name,p in ca.items():
    expected=[29,22,91.95] if name.startswith('SM_ForgeHammer') else [53,22,91.475]
    require(max(abs(x-y)for x,y in zip(p,expected))<.00005,(name,p))
    require(max(abs(x-y)for x,y in zip(p,cb[name]))<.00005,(name,p,cb[name]))
print(summary,ca,flush=True)
for value in summary.values():require(value['maxError']<=.00001,value)
def fingerprint(curves):
    digest=hashlib.sha256()
    for k in sorted(curves):
        digest.update(repr(k).encode());digest.update(curves[k].tobytes())
    return digest.hexdigest()
with (here/'motion.json').open('x',encoding='utf8')as f:
    json.dump(dict(frames=ref[:2],fps=ref[2],markers=events,channels=summary,centimeters=cb,
                   publishedCurves=fingerprint(a),bakedCurves=fingerprint(b)),f,indent=2)
