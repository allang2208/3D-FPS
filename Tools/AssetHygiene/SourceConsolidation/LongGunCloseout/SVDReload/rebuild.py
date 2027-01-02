"""Rebuild the SVD arm plane and return from the retained LeftArm inputs. Never reads prior derivatives."""
from pathlib import Path
import json,hashlib,sys,os,re,subprocess,shutil,argparse
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from motion_file import fbx
ROOT=HERE.parents[4]
WORK=ROOT/'Work/LongGunCloseout-20270101/SVDReload'
ORIGIN=Path('SourceAssets/SVDReloadLeftArm20260925')
PLANE=Path('SourceAssets/SVDReloadArmPlane20260930')
RETURN=Path('SourceAssets/SVDReloadReturn20261001')
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,why):
    if not ok:raise RuntimeError(str(why))
def dump(p,x):
    with p.open('x',encoding='utf-8')as f:json.dump(x,f,sort_keys=True,ensure_ascii=False,indent=1)
def read(p):return json.loads(p.read_bytes())
def actions():
    for family in ('base','angled','canted','prism','vertical'):
        for clip,end in (('reload',400),('reload_empty',515)):
            yield family,clip,end,'A_SVD_'+(''if family=='base'else family+'_')+clip
def pins():
    source=[ORIGIN/'Blends'/f'SVD_{f}_{c}_LeftArm.blend'for f,c,_,_ in actions()]
    source.extend([PLANE/'author_arm.py',RETURN/'author_return.py',PLANE/'import_receipt.json'])
    source.extend(Path('SourceAssets/M4Infima/Original/Blender_Source_Files_FreeFpsTemplate/Textures/Manny')/f'T_Manny_{i}_{role}.TGA'for i in ('01','02')for role in ('D','N'))
    source.extend(Path('SourceAssets')/d/'Textures'/(prefix+suffix+'.png') for d,prefix,suffixes in [
        ('SVDMatteDetail20260923','T_SVD_Magazine_',('BaseColor','Normal','ORM')),
        ('SVDDragunov20260922','T_SVD_',('pso_normal','svd_normal')),
        ('PSOSeamRepair20260923','T_SVD_Surface_pso_',('BaseColor','ORM')),
        ('SVDSurface20260923','T_SVD_Surface_svd_',('BaseColor','ORM'))] for suffix in suffixes)
    for p in source:need((ROOT/p).resolve(strict=True)==ROOT/p,p)
    return {p.as_posix():sha(ROOT/p)for p in source}
def call(folder,blender,script,name,*args):
    log=folder/name
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    cmd=[str(blender),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','48','--python',str(script),'--',*args]
    with log.open('xb')as f:
        v=subprocess.run(cmd,cwd=folder,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    s=log.read_text(encoding='utf-8',errors='replace')
    if v.returncode:raise RuntimeError(s[-1700:])
    errors=[row for row in s.splitlines()if re.search(r'\berror\b|Traceback|Missing library|not found|failed to read',row,re.I)]
    critical=[v for v in errors if not ('OpenImageIO write failed' in v and '.thumbnails' in v)]
    need(not critical,(log,critical[:5]))
def stage(folder,blender):
    original=pins()
    if (HERE/'approved.json').is_file():need(original==read(HERE/'approved.json')['inputs'],'Input drift')
    dump(folder/'inputs.json',original)
    adjusted={}
    for name,h in original.items():
        p=ROOT/name;t=folder/name;t.parent.mkdir(parents=True,exist_ok=True)
        if p.suffix=='.py':
            code=p.read_text(encoding='utf-8-sig')
            if p.name=='author_arm.py':
                before="P = Path('D:/FPS3D/FPSGAME')"
                need(code.count(before)==1,before)
                code=code.replace(before,"P = Path(__file__).resolve().parents[2]")
            opening='bpy.ops.wm.open_mainfile(filepath=str(src),use_scripts=False)'
            need(code.count(opening)==1,opening)
            code=code.replace(opening,'open_source(src)')
            t.write_text(code,encoding='utf8')
        else:
            shutil.copyfile(p,t)
            need(sha(t)==h,p)
        adjusted[name]=sha(t)
    dump(folder/'sources.json',adjusted)
    shutil.copyfile(HERE/'isolate.py',folder/'isolate.py')
    call(folder,blender,folder/'isolate.py','build.log','--export')
    need(all(sha(folder/n)==h for n,h in adjusted.items()),'mutated input')
    require_products(folder)
def require_products(folder):
    for phase,tag in [(PLANE,'ArmPlane'),(RETURN,'Return')]:
        for f,c,e,a in actions():
            p=folder/phase
            entry=read(p/f'authoring_{f}_{c}.json')
            need(entry['frames']==e and entry['action']==a,a)
            need((p/'Animations'/(a+'.fbx')).is_file() and (p/'Blends'/f'SVD_{f}_{c}_{tag}.blend').is_file(),a)
def cases(root):
    out={}
    for phase,tag in [(PLANE,'ArmPlane'),(RETURN,'Return')]:
        for f,c,e,a in actions():
            p=root/phase/'Blends'/f'SVD_{f}_{c}_{tag}.blend'
            out[f'{tag}_{f}_{c}']=dict(file=p.as_posix(),end=e,action=a,fbx=(root/phase/'Animations'/(a+'.fbx')).as_posix())
    return out
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()
def summary(folder,base,name,row):
    t=read(folder/('read_'+name+'.json'))['content']
    return dict(file=row['file'],fbx=fbx(base/row['fbx']),clock=t['clock'],active=t['active'],poses=t['poses'],
            bones=t['bone_count'],bind=t['bind'],actions=len(t['actions']),curves=sum(x['tracks']for x in t['actions'].values()),
            keys=sum(x['keys']for x in t['actions'].values()),action_data=digest(t['actions']),mesh_count=len(t['meshes']),
            vertices=sum(x['vertices']for x in t['meshes'].values()),faces=sum(x['faces']for x in t['meshes'].values()),
            meshes=digest(t['meshes']),images=digest(t['images']),materials=digest(t['material_nodes']),objects=t['objects'],content=digest(t))
def finish(folder):
    baseline=read(HERE/'approved.json')
    records=read(folder/'reads.json')
    refs=read(folder/'inputs.json')
    need(refs==baseline['inputs']==pins(),'Declared input changed')
    loaded=[r['path']for r in records['loads']]
    need(len(loaded)==20 and not records['denied'],records['denied'])
    need(set(loaded[:10])=={n for n in refs if n.endswith('.blend')},'first stage')
    need(set(loaded[10:])=={r['file']for r in cases(Path('.')).values()if 'ArmPlane' in r['file']},'second stage')
    rows={}
    for name,row in cases(Path('.')).items():
        t=summary(folder,folder,name,row)
        old=baseline['scenes'][name]
        need(t==old,(name,[k for k in t if t[k]!=old[k]]))
        ext=read(folder/('read_'+name+'.json'))['external']
        need(len(ext)==13 and all(s.startswith('//') for s in ext.values()),name)
        rows[name]=t
    totals=dict(scenes=len(rows),action_instances=sum(t['actions']for t in rows.values()),
        keyed_values=sum(t['keys']for t in rows.values()),clip_frames=sum(t['clock'][1]+1 for t in rows.values()),
        fbx_curves=sum(t['fbx']['curves']for t in rows.values()),fbx_keys=sum(t['fbx']['keys']for t in rows.values()),
        source_count=len(refs),external_per_scene=13,missing_after=0)
    logs=(folder/'read.log').read_text(encoding='utf8',errors='replace')+'\n'+(folder/'build.log').read_text(encoding='utf8',errors='replace')
    thumb=[ln for ln in logs.splitlines() if 'OpenImageIO write failed' in ln and '.thumbnails' in ln]
    dump(folder/'host-notes.json',dict(profile_thumbnail_write_failure_count=len(thumb),lines=thumb))
    dump(folder/'verified.json',dict(summary=totals,inputs=refs,results=rows,origin='approved.json',
        textures=baseline['textures'],passed=True,gameplay_tested=False))
    dump(folder/'output-files.json',{p.relative_to(folder).as_posix():sha(p)for p in folder.rglob('*') if p.is_file()})
    print('SVD_RELOAD_VERIFIED',totals,flush=True)
def inspect(folder,blender):
    dump(folder/'cases.json',dict(mode='current',cases=cases(Path('.')),inputs=read(folder/'inputs.json')))
    shutil.copyfile(HERE/'measure.py',folder/'measure.py')
    call(folder,blender,folder/'measure.py','read.log')
    finish(folder)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('job')
    ap.add_argument('--blender',type=Path,default=BLENDER)
    args=ap.parse_args()
    need(re.fullmatch('[a-zA-Z0-9_-]{1,50}',args.job),args.job)
    out=WORK/args.job
    need(out.resolve()==out,out)
    need((HERE/'approved.json').is_file(),'Missing approved source controls')
    out.mkdir(parents=True)
    stage(out,args.blender)
    inspect(out,args.blender)
