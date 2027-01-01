"""Evaluate raw curve identity for both action families. Keep linked rigs inside the checkout."""
import bpy,numpy as np,json,sys,hashlib,os
from pathlib import Path
base=Path(sys.argv[-1]).resolve(strict=True)
doc=json.loads((base/'use.json').read_bytes());report={};seen=set();bad=[]
def require(ok,msg):
    if not ok:raise RuntimeError(str(msg))
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):raise RuntimeError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    p=os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
    if p.startswith(os.path.normcase(str(base))+'\\'):
        seen.add(os.path.relpath(p,base).replace('\\','/'));return
    if p.startswith(('d:\\','f:\\','y:\\','\\\\')):bad.append(p);raise RuntimeError(p)
sys.addaudithook(guard)
for n,h in doc['inputs'].items():
    p=base/n
    with p.open('rb')as f:require(hashlib.file_digest(f,'sha256').hexdigest()==h,n)
def check_path(lib,path):
    p=Path(bpy.path.abspath(path,library=lib)).resolve(strict=True)
    require(p.is_relative_to(base)and p.relative_to(base).as_posix()in doc['inputs'],p)
for n,d in doc['scenes'].items():
    require('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(base/n),load_ui=False,use_scripts=False),n)
    for lib in bpy.data.libraries:
        require(not lib.is_missing,lib.name);check_path(lib.parent,lib.filepath)
    for im in bpy.data.images:
        if im.source=='FILE'and im.filepath and not im.packed_file:check_path(im.library,im.filepath)
    results={}
    for role,names in d.items():
        require(len(names)==11,role)
        for name in names:
            action=bpy.data.actions[name];curves={}
            for layer in action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            key=fc.data_path+'#'+str(fc.array_index)
                            require(key not in curves and not fc.modifiers and not fc.sampled_points,key)
                            h=hashlib.sha256(str([fc.extrapolation,fc.mute,fc.is_valid]).encode())
                            count=len(fc.keyframe_points)
                            for field in ('co','handle_left','handle_right'):
                                a=np.empty(count*2,dtype='f4');fc.keyframe_points.foreach_get(field,a);h.update(a.tobytes())
                            for field in ('interpolation','easing','handle_left_type','handle_right_type'):
                                a=np.empty(count,dtype='i4');fc.keyframe_points.foreach_get(field,a);h.update(a.tobytes())
                            curves[key]=(count,h.hexdigest())
            require(curves,name)
            results[name]=dict(role=role,total=sum(t[0]for t in curves.values()),paths=len(curves),digest=hashlib.sha256(json.dumps(curves,sort_keys=True).encode()).hexdigest())
    report[n]=results
    print(Path(n).name,len(results),sum(r['paths']for r in results.values()),flush=True)
require(not bad,bad)
with (base/'result.json').open('x')as f:json.dump(report,f,sort_keys=True)
with (base/'reads.json').open('x')as f:json.dump(dict(seen=sorted(seen),bad=bad),f)
