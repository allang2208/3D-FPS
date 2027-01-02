"""Offline Blender worker for B-04. Accepts only the staged inputs and targets."""
import sys,os,hashlib,json,runpy,bpy
from pathlib import Path
import numpy as np
sys.dont_write_bytecode=True
base=Path.cwd().resolve()
binroot=Path(bpy.app.binary_path).resolve().parent
job=Path(sys.argv[sys.argv.index('--')+1])
log=Path(sys.argv[sys.argv.index('--')+2])
access=set()
blocked=[]
def need(x,n):
    if not x:raise RuntimeError(str(n))
def path_check(p):
    q=Path(p).resolve()
    if q.is_relative_to(base):
        access.add(q.relative_to(base).as_posix())
    elif not q.is_relative_to(binroot):
        blocked.append(str(q));raise RuntimeError('External file '+str(q))
    return q
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):raise PermissionError(event)
    if event=='open' and isinstance(args[0],(str,bytes)):path_check(os.fsdecode(args[0]))
def state():
    result={}
    for lib in bpy.data.libraries:
        p=path_check(bpy.path.abspath(lib.filepath,library=lib.parent))
        need(p.exists(),p)
    for im in bpy.data.images:
        if im.source in {'GENERATED','VIEWER'}:continue
        if im.packed_file:
            result[im.name]=('packed',len(im.packed_file.data))
            continue
        p=path_check(bpy.path.abspath(im.filepath,library=im.library))
        need(p.is_file(),p)
        im.reload();need(im.size[0]>0 and im.size[1]>0,p)
        result[im.name]=(p.relative_to(base).as_posix(),list(im.size))
    need(not any(x.is_missing for x in bpy.data.objects),'missing objects')
    need(not (bpy.data.movieclips or bpy.data.cache_files or bpy.data.volumes or bpy.data.sounds),'unregistered source')
    return result
def open_checked(p):
    path_check(p)
    bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
    return state()
def record_action():
    scene=bpy.context.scene;rig=bpy.data.objects['SK_RuneSword_Rig']
    action=rig.animation_data.action
    curves=[]
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for c in bag.fcurves:
                    v=np.empty(len(c.keyframe_points)*2,dtype='<f4')
                    c.keyframe_points.foreach_get('co',v)
                    need(np.isfinite(v).all(),c.data_path)
                    curves.append((c.data_path,c.array_index,len(c.keyframe_points),hashlib.sha256(v.tobytes()).hexdigest()))
    info={b.name:(b.parent.name if b.parent else '',list(map(list,b.matrix_local))) for b in rig.data.bones}
    poses=hashlib.sha256()
    for i in range(scene.frame_start,scene.frame_end+1):
        scene.frame_set(i)
        for bone in rig.pose.bones:poses.update(np.asarray(bone.matrix,dtype='<f4').tobytes())
    need(len(curves)>0 and len(info)>0,action.name)
    return dict(frames=[scene.frame_start,scene.frame_end],fps=scene.render.fps/scene.render.fps_base,
        rig=hashlib.sha256(json.dumps(info,sort_keys=True).encode()).hexdigest(),bones=len(info),
        curves=len(curves),keys=sum(q[2]for q in curves),clock=hashlib.sha256(json.dumps(sorted(curves)).encode()).hexdigest(),poses=poses.hexdigest())
sys.addaudithook(guard)
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
if hasattr(bpy.context.preferences.filepaths,'file_preview_type'):bpy.context.preferences.filepaths.file_preview_type='NONE'
if job.suffix=='.blend':
    ext=open_checked(job)
    report=record_action()
else:
    from types import ModuleType
    module=ModuleType('approved_io')
    module.open_checked=open_checked
    sys.modules['approved_io']=module
    runpy.run_path(str(job),run_name='__main__')
    ext=state()
    report=record_action()
need(not blocked,blocked)
with log.open('x',encoding='utf8')as f:json.dump(dict(result=report,images=ext,access=sorted(access),blocked=blocked),f,indent=1)
