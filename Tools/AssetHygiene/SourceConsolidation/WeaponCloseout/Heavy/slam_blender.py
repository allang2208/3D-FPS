"""Isolated solver and cold-read of the two heavy attack actions."""
from pathlib import Path
import bpy,sys,json,os,hashlib,runpy,numpy as np,ast,copy,math
root=Path.cwd()
mode=sys.argv[-1]
allowed=json.loads((root/'staged.json').read_bytes())
seen=set()
denied=[]
assets=Path(bpy.app.binary_path).resolve().parent
subject=root/'SourceAssets/SteelWarhammer20261014/HeavySlamV4'
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):raise PermissionError(event)
    if event!='open' or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(assets):return
    if not p.is_relative_to(root):
        denied.append(str(p));raise PermissionError(p)
    seen.add(p.relative_to(root).as_posix())
sys.dont_write_bytecode=True
sys.addaudithook(guard)
def need(cond,msg):
    if not cond:raise ValueError(str(msg))
def external():
    paths={}
    for lib in bpy.data.libraries:
        p=Path(bpy.path.abspath(lib.filepath,library=lib.parent)).resolve()
        paths[lib.name]=p.relative_to(root).as_posix()
    for i in bpy.data.images:
        if i.source in ('GENERATED','VIEWER')or i.packed_file:continue
        p=Path(bpy.path.abspath(i.filepath,library=i.library)).resolve()
        paths[i.name]=p.relative_to(root).as_posix()
        need(p.is_file() and min(i.size)>0,p)
    need(set(paths.values())<=set(allowed),paths)
    need(not any(o.is_missing for o in bpy.data.objects),'missing object')
    return paths
def open_clearance(filepath):
    p=Path(filepath).resolve()
    need(p.relative_to(root).as_posix() in allowed,p)
    bpy.ops.wm.open_mainfile(filepath=filepath,load_ui=False,use_scripts=False)
    return external()
bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
bpy.context.preferences.filepaths.save_version=0
if mode=='solve':
    f=subject/'author_heavy.py'
    original=f.read_text(encoding='utf8')
    need(original.count('bpy.ops.wm.open_mainfile(')==1,'opening')
    code=original.replace('bpy.ops.wm.open_mainfile(','initial_links=open_clearance(')
    state={'__file__':str(f),'__name__':'__main__','open_clearance':open_clearance}
    exec(compile(code,str(f),'exec'),state)
    report={'links':state['initial_links']}
else:
    bpy.ops.wm.open_mainfile(filepath=str(subject/'Warhammer_HeavySlam_Editable.blend'),load_ui=False,use_scripts=False)
    rig=bpy.data.objects['SK_RusticPickaxe_Rig']
    report={'links':external(),'bones':{b.name:[b.parent.name if b.parent else '',list(map(list,b.matrix_local))]for b in rig.data.bones},'actions':{}}
    for name in ['A_Warhammer_HeavyCharge','A_Warhammer_HeavyRelease']:
        a=bpy.data.actions[name]
        h=hashlib.sha256();keys=curves=0
        for l in a.layers:
            for s in l.strips:
                for bag in s.channelbags:
                    for c in bag.fcurves:
                        h.update((c.data_path+'#'+str(c.array_index)).encode())
                        for prop in ('co','handle_left','handle_right'):
                            pts=np.empty(2*len(c.keyframe_points),dtype='f4')
                            c.keyframe_points.foreach_get(prop,pts)
                            need(np.isfinite(pts).all(),c.data_path)
                            h.update(pts.tobytes())
                        keys+=len(c.keyframe_points);curves+=1
        need(keys>0 and curves>0,name)
        report['actions'][name]=dict(sha=h.hexdigest(),keys=keys,curves=curves,range=list(a.frame_range))
    report['fps']=bpy.context.scene.render.fps
need(not denied,denied)
with (root/(mode+'.json')).open('x',encoding='utf8')as f:json.dump(dict(results=report,reads=sorted(seen),denied=denied),f,indent=1)
