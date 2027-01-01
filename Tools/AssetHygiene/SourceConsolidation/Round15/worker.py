"""Blender worker for an isolated rifle source checkout."""
from pathlib import Path
import sys,os,hashlib,json,ast,math,array,runpy
import bpy
from mathutils import Quaternion,Vector
base=Path(sys.argv[-2]).resolve(strict=True);job=sys.argv[-1];src=base/'SourceAssets'
out=base/'Products';out.mkdir(exist_ok=True)
sys.dont_write_bytecode=True
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
def need(x,reason):
    if not x:raise RuntimeError(str(reason))
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,r):
    with p.open('x',encoding='utf8')as f:json.dump(r,f,ensure_ascii=False,sort_keys=True)
seen=set();denied=[]
def guard(e,args):
    if e in ('socket.connect','subprocess.Popen','os.system'):raise RuntimeError(e)
    if e!='open'or not isinstance(args[0],(str,bytes)):return
    n=os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
    if n.startswith(os.path.normcase(str(base))+'\\'):seen.add(os.path.relpath(n,base).replace('\\','/'));return
    if n.startswith(('d:\\','f:\\','y:\\','\\\\')):
        denied.append(n);raise RuntimeError(n)
sys.addaudithook(guard)
doc=read(base/'manifest.json')
for n,r in doc['files'].items():
    p=base/n;need(p.resolve(strict=True)==p and p.is_relative_to(base)and sha(p)==r['sha'],n)
def refs():
    allowed=doc['files']
    def check(s):
        p=Path(s).resolve(strict=True)
        need(p.is_relative_to(base)and p.relative_to(base).as_posix()in allowed,p)
    for lib in bpy.data.libraries:
        check(bpy.path.abspath(lib.filepath,library=lib.parent));need(not lib.is_missing,lib.name)
    for im in bpy.data.images:
        if im.source!='FILE' or im.type in ('RENDER_RESULT','COMPOSITING'):continue
        if not im.packed_file and im.filepath:check(bpy.path.abspath(im.filepath,library=im.library))
        need(min(im.size)>0,im.name)
    need(not any(z.is_missing for z in bpy.data.objects),'missing object')
def fingerprint(a):
    curves={(c.data_path,c.array_index):c for l in a.layers for s in l.strips for bag in s.channelbags for c in bag.fcurves}
    h=hashlib.sha256();count=0
    for k,c in sorted(curves.items()):
        h.update(str(k).encode());q=c.keyframe_points
        ar=array.array('f',[0])*(2*len(q))
        if q:q.foreach_get('co',ar)
        h.update(ar);count+=len(q)
    return [len(curves),count,h.hexdigest()]
results={};extra={};expected={}
def load_seed(p):
    n=p.stem;r=doc['jobs'][n]
    need(base/r['scene']==p and n not in expected,n)
    need('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False),p)
    refs()
    rig=bpy.data.objects['SK_M4_Infima'];scene=bpy.context.scene
    final=rig.animation_data.action
    need(final.name==r['final'],(n,final.name))
    seed=bpy.data.actions[r['seed']]
    need(seed!=final and list(seed.frame_range)==list(final.frame_range),(n,seed.name,seed.frame_range,final.frame_range))
    expected[n]=dict(seed=fingerprint(seed),final=fingerprint(final),fps=scene.render.fps/scene.render.fps_base,span=list(final.frame_range))
    rig.animation_data.action=seed;rig.animation_data.action_slot=seed.slots[0]
    bpy.data.actions.remove(final,do_unlink=True)
    return rig,scene
def confirm(p,a):
    info=expected[p.stem];r=doc['jobs'][p.stem]
    actual=fingerprint(a)
    need(a.name==r['final']and list(a.frame_range)==info['span']and actual==info['final'],(p.name,a.name,actual,info))
    need(info['seed']==fingerprint(bpy.data.actions[r['seed']]),'seed mutation')
    results[p.stem]=info
    print('MATCH',p.stem,actual[:2],flush=True)
def python_run(p,**env):
    runpy.run_path(str(p),init_globals={'output':out,'load_seed':load_seed,'confirm':confirm,**env},run_name='__main__')
def arm_readers():
    root=src/'RifleQuickMeleeShared'
    modfile=root/'rifle_arm_support.py'
    readers={}
    for key in doc['readers']:
        p=base/key
        tree=ast.parse(p.read_text(encoding='utf-8-sig'))
        env={'S':src,'P':p.parent,'O':p.parent,'sys':sys}
        stmt=next(s for s in tree.body if isinstance(s,(ast.Assign,ast.Expr)) and 'RifleQuickMeleeShared'in ast.unparse(s))
        imp=next(s for s in tree.body if isinstance(s,ast.ImportFrom)and s.module=='rifle_arm_support')
        entries=sys.path[:]
        try:
            sys.modules.pop('rifle_arm_support',None)
            exec(compile(ast.Module(body=[stmt,imp],type_ignores=[]),str(p),'exec'),env)
            module=sys.modules['rifle_arm_support']
            need(Path(module.__file__).resolve()==modfile,key)
            theta=module.axial_angle(Quaternion((1,0,0),.5),Vector((1,0,0)))
            need(abs(theta-.5)<1e-6,key)
            readers[key]=[sha(modfile),[a.name for a in imp.names]]
        finally:sys.path[:]=entries
    need(len(readers)==7,'consumers')
    extra['readers']=readers
    return module
if doc['id']=='B-03':
    need(job in ('angled','prism'),job)
    python_run(src/'AKMGripReturn20260911/preserve_polish.py',variants=[job])
    need(len(results)==4,job)
    # The live downstream rig builder consumes the newly produced Final scenes.
    p=src/'AKMArmSupport20260911/build.py'
    code=p.read_text(encoding='utf8')
    code=code.replace("variant=sys.argv[sys.argv.index('--')+1];out=O/variant","variant=selection;out=output/('Support_'+variant)")
    code=code.replace("['idle','aim','fire','aim_fire','equip','reload','reload_empty','drum_reload','drum_reload_empty']","['reload','reload_empty','drum_reload','drum_reload_empty']")
    code=code.replace("base=O.parent/('AKMGripReturn20260911/Final' if 'reload' in clip else 'AKMAttachments20260911')","base=output/'Final'")
    need('base=output/'in code and 'out=output/'in code and "'idle','aim'"not in code,'support recipe')
    # The arm recipe reuses 'output' for its list of poses. Use a separate root for every clip.
    code=code.replace("base=output/'Final'","base=product_root/'Final'")
    exec(compile(code,str(p),'exec'),dict(__file__=str(p),selection=job,output=out,product_root=out))
    extra['downstream']={k:[x['frames'],x['max_hand_error_m'],x['max_digit_error_m']]for k,x in read(out/('Support_'+job)/'validation.json').items()}
    need(len(extra['downstream'])==4,job)
else:
    n=src/'M4QuickMeleeRefine20260919N'
    module=arm_readers()
    python_run(n/'inspect_contact.py')
    rig=bpy.data.objects['SK_M4_Infima']
    support=module.ArmSupport(rig,{b.name:b.matrix.copy() for b in rig.pose.bones})
    extra['stations']=support.stations
    python_run(n/'author_natural.py',selected_profiles=[v['category']for v in doc['jobs'].values()])
    need(len(results)==6,job)
for stem,info in results.items():
    spec=doc['jobs'][stem];p=out/('Final'if doc['id']=='B-03'else '')/spec['category']/(stem+'.blend')
    need('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False),p)
    refs()
    rig=bpy.data.objects['SK_M4_Infima']
    need(fingerprint(rig.animation_data.action)==info['final']and fingerprint(bpy.data.actions[spec['seed']])==info['seed'],p)
need(not denied,denied)
save(out/(job+'.json'),dict(actions=results,extra=extra,read=sorted(seen),denied=denied))
print('COMPLETE',job,flush=True)
