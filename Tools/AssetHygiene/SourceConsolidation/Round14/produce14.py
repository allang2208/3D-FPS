"""Clean production worker. No original root, Y archive, or FBX reference is used as a generation input."""
from pathlib import Path
import array,os,sys,hashlib,json,math,runpy
def need(v,why):
    if not v:raise RuntimeError(str(why))
def read(p):return json.loads(p.read_bytes())
def save(p,d):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('x',encoding='utf8')as f:json.dump(d,f,ensure_ascii=False,sort_keys=True)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
base=Path(sys.argv[-2]).resolve(strict=True);name=sys.argv[-1]
staging=base/'SourceAssets';v4=staging/'RifleMagazineGrip20260922/IndexClearanceV4';target=base/'Artifacts';target.mkdir(exist_ok=True)
observed=set();blocked=[]
def guard(event,args):
    if event in ('socket.connect','os.system','subprocess.Popen'):raise RuntimeError('unexpected process/network')
    if event!='open' or not isinstance(args[0],(bytes,str)):return
    p=os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
    if p.startswith(os.path.normcase(str(base))+'\\'):
        observed.add(os.path.relpath(p,base).replace('\\','/'));return
    if p.startswith(('d:\\','f:\\','y:\\','\\\\')):
        blocked.append(p);raise RuntimeError('outside allowed root: '+p)
if '--' not in sys.argv:
    import platform
    platform.uname()
sys.addaudithook(guard)
task=read(base/'manifest.json')
def check_inputs():
    for path,rec in task['files'].items():
        f=base/path
        need(f.is_relative_to(base)and f.resolve(strict=True)==f and sha(f)==rec['hash'],path)
def solver():
    import numpy as np
    from scipy.spatial.transform import Rotation
    def norm(a,b):return float(np.max(np.abs(np.array(a)-np.array(b))))
    def compare_q(a,b):
        need(set(a)==set(b),'finger set')
        return max(min(norm(a[k],b[k]),norm(a[k],-np.array(b[k])))for k in a)
    grip=read(v4/'selected_grasp.json');transition=read(v4/'transitions.json')
    # Replay the accepted finite parameters rather than run a new optimizer
    # search. Generate the fitted surface and transition quaternions again.
    files={'author_index.py':"    solved=minimize(",'author_transitions.py':"    solved=minimize("}
    results={}
    for script,cut in files.items():
        p=v4/script;src=p.read_text(encoding='utf8')
        need(cut in src,p)
        stop='    basis,p,skin=posed(solved.x)' if script.startswith('author_index') else '    opened=opens(solved.x)'
        source=src[:src.index(cut)]+"    from types import SimpleNamespace\n    solved=SimpleNamespace(x=np.array(params[gun]),success=True,message='replay')\n"+src[src.index(stop):]
        which='index_correction_degrees' if script.startswith('author_index')else 'open_delta_degrees'
        params={k:v[which] for k,v in (grip if script.startswith('author_index')else transition).items()}
        # The acceptance files are read-only master inputs. Route newly generated data to Products.
        for field in ('selected_grasp.json','contact_diagnosis.json','transitions.json'):
            source=source.replace("(O/'"+field+"').write_text(","(dest/'"+field+"').write_text(")
        ctx={'__file__':str(p),'__name__':'__main__','params':params,'dest':target}
        exec(compile(source,str(p),'exec'),ctx)
    new=read(target/'selected_grasp.json');tx=read(target/'transitions.json')
    for gun,row in grip.items():
        e=[compare_q(new[gun]['finger_basis'],row['finger_basis']),norm(new[gun]['skin'],row['skin']),compare_q(tx[gun]['open_basis'],transition[gun]['open_basis'])]
        need(max(e)<1e-6,(gun,e));results[gun]=e
    for folder,script,marker in [('SVDMagazineFit20260923','fit_grasp.py','start=np.zeros('),('SVDReloadHandRepair20260923','fit_hand.py','fit=least_squares(')]:
        p=staging/folder/script;source=p.read_text(encoding='utf8')
        ctx={'__file__':str(p),'__name__':'replay'}
        exec(compile(source[:source.index(marker)],str(p),'exec'),ctx)
        baseline=read(p.parent/'grasp_fit.json')
        H,Q,points,skin=ctx['posed'](np.array(baseline['parameters']))
        def quat(r):
            if isinstance(r,Rotation):r=r.as_matrix()
            t=Rotation.from_matrix(np.array(r)[:3,:3]).as_quat()
            return [float(t[3]),*map(float,t[:3])]
        qs={n:quat(q)for n,q in Q.items()}
        e=[norm(H,baseline['hand_in_mag']),compare_q(qs,baseline['finger_basis'])]
        need(max(e)<1e-6,(folder,e))
        save(target/(folder+'.json'),dict(hand_in_mag=H.tolist(),finger_basis=qs,skin=skin.tolist()))
        results[folder]=e
    return results
def load_blender():
    import bpy
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
    sys.path.insert(0,str(v4))
    import build_index_animations as writer
    return bpy,writer
def action_state(o,writer):
    return [(x.name,x.animation_data.action.name,writer.sig(x.animation_data.action)) for x in sorted(o,key=lambda c:c.name) if x.animation_data and x.animation_data.action]
def potion():
    bpy,writer=load_blender()
    p=staging/'PotionUse20260926'
    runpy.run_path(str(p/'author_left_hand.py'),run_name='__main__')
    res={}
    for group in ('hp_potion','mp_potion'):
        path=p/('AKM_V7_'+group+'_DrinkThrow.blend')
        need('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False),group)
        scene=bpy.context.scene
        res[group]=dict(bindings=action_state(scene.objects,writer),fps=scene.render.fps,frames=[scene.frame_start,scene.frame_end],
                        markers=sorted((m.name,m.frame)for m in scene.timeline_markers))
    return res
def reloads():
    bpy,writer=load_blender();result={}
    t=staging/'AKMA762GripTwist20260925'
    script=t/'author_thumb4.py';text=script.read_text(encoding='utf8')
    # Use the actual later correction implementation against the just rebuilt action.
    env={'__file__':str(script),'__name__':'thumb_pass'}
    exec(compile(text[:text.index('SOURCES = ')],str(script),'exec'),env)
    body=text[text.index("    r = bpy.data.objects['SK_M4_Infima']"):text.index("    out = O / 'v4'")]
    import textwrap
    fn=compile(textwrap.dedent(body),str(script),'exec')
    for index,key in enumerate(task['jobs']):
        if index%task['workers']!=int(name[-1]):continue
        output=writer.one(base,task,key,target)
        gun,magaz,family,clip=key.split('/')
        p=Path(output['scene'])
        ctx={**env,'gun':gun,'magaz':magaz,'family':family,'clip':clip,'stem':p.stem}
        exec(fn,ctx)
        writer.export(ctx['r'],ctx['sc'],target/'Thumb4'/Path(key).parent/(p.stem+'.fbx'),ctx['step'])
        result[key]=dict(**output,thumb=writer.sig(ctx['act']),thumb_step=ctx['step'])
        print('TRACK DONE',key,flush=True)
    return result
def a762():
    bpy,writer=load_blender()
    report={}
    for folder,script in [('A762EmptySupport20260922','author_support.py'),('A762RightCharge20260922','author_charge.py')]:
        p=staging/folder
        jobs=read(p/'sources.json')
        for row in jobs['animations']:
            f=Path(row['source'][0])
            rel=f.parts[f.parts.index('SourceAssets')+1:]
            src=staging.joinpath(*rel)
            need(src.is_relative_to(staging)and src.with_suffix('.blend').is_file(),src)
            row['source']=[str(src)]
        # Keep import receipts intact and inject only the local input mapping.
        src=(p/script).read_text(encoding='utf8')
        token="json.loads((O/'sources.json').read_text())"
        need(token in src,script)
        ctx={'__file__':str(p/script),'__name__':'__main__','isolated':jobs}
        exec(compile(src.replace(token,'isolated'),str(p/script),'exec'),ctx)
        receipt=read(p/'authoring.json')
        need(set(receipt)=={'base','angled','canted','vertical','prism'},folder)
        for k,r in receipt.items():
            need(Path(r['fbx']).is_relative_to(p) and Path(r['fbx']).is_file(),r['fbx'])
            report[folder+'/'+k]=dict(file=Path(r['fbx']).relative_to(base).as_posix(),rate=r['rate'],frames=r['frames'])
    return report
check_inputs()
if name=='fit':value=solver()
elif name=='potion':value=potion()
elif name.startswith('reload'):value=reloads()
elif name=='support':value=a762()
else:raise ValueError(name)
need(not blocked,blocked)
save(target/(name+'.json'),dict(result=value,read=sorted(observed),denied=blocked))
print('DONE',name,len(value),flush=True)
