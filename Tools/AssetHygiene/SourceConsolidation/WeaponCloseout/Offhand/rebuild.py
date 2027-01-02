"""Offhand author entry. All steps write only to one virgin Work directory. Never launch UE."""
from pathlib import Path
import sys,os,re,json,hashlib,shutil,subprocess,argparse
from collections import Counter
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
WORK=ROOT/'Work/WeaponCloseout-20270101-0252/Offhand'
TOOL=HERE.relative_to(ROOT).as_posix()+'/'
DATA=(ROOT/'Content').resolve().parent
BL=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
A='SourceAssets/OneHandAxe20261101/'
C=A+'BladeVariants20261102/'
R=C+'CrescentReferenceR4_20261104/'
F=R+'FactoryFinish20261104/'
H=C+'ContinuousBladesR5_20261104/'
B='SourceAssets/SpellbookEvildeer20261009/'
V=B+'GripPhotoV3/'
S='FData/ArtProduction/SourceAssets/Weapons/ApprenticeStaff20260927/'
SP='Source/FPSGAME/Weapons/Spellbook/'
L='SourceAssets/ProductionMasters_20261228/'
LIB=L+'Editions/AlchemySpellbookCollection_20261231.json'
T='FData/ArtProduction/SourceAssets/Weapons/WoodenTorch20261122/'
K='SourceAssets/Kukri20261020/'
U='SourceAssets/Weapons/Shields/WoodenBuckler/'
MAP='SourceAssets/HighlandClaymoreMeshy20260922/ClovenSurface20261002/BladeMetal20261002/author_textures.py'
TEX='T_TacticalHatchet_Head_SwiftCrescent_R4'
SKIN='SourceAssets/ModularOutfit20260925/BarePalmV7/M4_original.json'
ANAT='SourceAssets/ModularOutfit20260924/OriginalShapeBareM4/BareUpperArmsV6/M4_bare_shape.json'
def req(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def put(p,v):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('x',encoding='utf8',newline='\n')as f:json.dump(v,f,ensure_ascii=False,indent=1)
def src(n):
    p=DATA/n[6:]if n.startswith('FData/')else ROOT/n
    req(not Path(n).drive and '..'not in Path(n).parts and p.resolve(strict=True)==p,p)
    return p
def text(p):return p.read_text(encoding='utf-8-sig')
def local(d,n):return d/n.replace('FData/ArtProduction/SourceAssets/Weapons/','SourceAssets/')
def copy(d,ins):
    seen={};d.mkdir(parents=True)
    for n in sorted(set(ins)|{TOOL+'local.py'}):
        p=src(n);h=sha(p);q=local(d,n);q.parent.mkdir(parents=True,exist_ok=True)
        req(q.resolve()==q and not q.exists() and q.is_relative_to(d),q)
        selected=globals().get('CANDIDATE',{}).get(n,p)
        shutil.copyfile(selected,q)
        req(sha(q)==sha(selected),p);seen[n]=h
        if selected!=p:put(d/(selected.stem+'-switch.json'),dict(source=n,previous=h,switched=sha(q)))
    put(d/'pins.json',seen)
    return seen
def change(p,a,b):
    s=text(p)
    if b in s:return
    req(s.count(a)==1,(p,a));p.write_text(s.replace(a,b),encoding='utf8')
def launch(d,n,blender=False,args=None):
    p=local(d,n)
    head=[str(BL),'-b','--factory-startup','--disable-autoexec','--offline-mode','-t','2','--python-exit-code','42','--python']if blender else [sys.executable,'-I','-B','-X','utf8']
    log=d/(p.stem+'.log')
    with log.open('xb')as fp:
        v=subprocess.run(head+[str(d/TOOL/'local.py'),'--',str(p)]+(args or []),cwd=d,stdout=fp,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW |subprocess.BELOW_NORMAL_PRIORITY_CLASS,env=dict(os.environ,FPS_PROJECT_ROOT=str(d),PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'))
    if v.returncode:raise RuntimeError(text(log)[-1700:])
    req(not read(d/(p.stem+'-reads.json'))['denied'],n)
def fbx(actual,reference):
    sys.path.insert(0,str(HERE.parents[1]/'Round16'))
    from mesh16 import mesh
    if actual.name=='SM_HearthFlameVolume.fbx':
        # The flame exit shell is intentionally material-free. Retain the exact array check.
        path=HERE.parents[1]/'Round16/mesh16.py'
        loader={};code=text(path)
        req(code.count("in geom and mats,path)")==1,path)
        exec(compile(code.replace("in geom and mats,path)","in geom,path)"),str(path),'exec'),loader)
        mesh=loader['mesh']
    x,m=mesh(actual);y,n=mesh(reference)
    req(m==n and x.keys()==y.keys(),actual)
    diffs={}
    for a in x:
        req(x[a].shape==y[a].shape,(actual,a))
        if not np.array_equal(x[a],y[a]):
            delta=np.abs(x[a].astype(float)-y[a]).max()
            req(('Tangent'in a or 'Binormal'in a)and delta<1e-6,(actual,a,float(delta)))
            diffs[a]=float(delta)
    indices=x['/PolygonVertexIndex']
    return dict(arrays=len(x),rounding=diffs,slots=m,triangles=int(indices.size-2*np.count_nonzero(indices<0)),reference=sha(reference))
def only(out,d,pins):
    req(all(sha(src(n))==h for n,h in pins.items()),'drift')
    put(d/'compared.json',out)
    print(d,out.keys(),flush=True)
def book(d):
    files=[SKIN,ANAT,TOOL+'clamp.json',B+'Spellbook_Alchemy.blend',SP+'SpellbookCarryTuning.h',
        S+'ReleaseAnatomy20261001/full-pose.json',S+'LeftGaitV16/left-gait.json',S+'LeftGaitV16/Staff_FreeLeftGait_V16.blend',
        V+'author_grip.py',V+'save_editable.py',TOOL+'book_state.py']
    files.extend('SourceAssets/'+s for s in read(src(LIB))['images'])
    pins=copy(d,files)
    change(d/V/'author_grip.py',"previous = read(P.parent/'GripPhotoV2/grip.json')","previous = read(ROOT/"+repr(TOOL+'clamp.json')+")")
    launch(d,V+'author_grip.py')
    header=SP+'SpellbookAuthoredGrip.h'
    poses=read(d/V/'grip.json')
    req(poses==read(src(V+'grip.json')),'pose data differs')
    req(text(d/header)==text(src(header)),'header differs')
    change(d/V/'save_editable.py','bpy.ops.file.pack_all()',"""for image in bpy.data.images:
    if image.source!='FILE' or image.packed_file or not image.filepath:continue
    candidate=ROOT/'SourceAssets/ProductionMasters_20261228/Textures'/Path(image.filepath).name[:2]/Path(image.filepath).name
    if not candidate.is_file():raise ValueError(candidate)
    image.filepath=str(candidate);image.reload()
bpy.ops.file.pack_all()""")
    launch(d,V+'save_editable.py',True)
    launch(d,TOOL+'book_state.py',True)
    state=read(d/'book-state.json')
    req(state==read(HERE/'grip-baseline.json'),'saved book differs')
    only(dict(header=sha(d/header),normalized_header=True,frames=len(poses['poses']),bones=len(poses['arm_order']),editable=state),d,pins)
def steel(d):
    pins=copy(d,[F+'transfer_textures.py',F+'factory_steel.npz',F+'target_surface.npz',F+'surface_source.json',MAP,TOOL+'steel.npz']+[A+f'Textures/source_image_0{i}.png'for i in range(3)])
    source=read(d/F/'surface_source.json')
    for k,p in source['textures'].items():source['textures'][k]=str(d/A/'Textures'/Path(p).name)
    (d/F/'surface_source.json').write_text(json.dumps(source),encoding='utf8')
    (d/F/'Textures').mkdir()
    script=d/F/'transfer_textures.py'
    s=text(script);i=s.index("if prefix=="+repr(TEX)+":")if 'steel.npz'in s else s.index("old=Image.open(P/'Before/Textures'");j=s.index('out={key:',i)
    script.write_text(s[:i]+"with np.load(P.parents[4]/"+repr(TOOL+'steel.npz')+") as data:old=data['mask'][:,:,None]\n"+s[j:],encoding='utf8')
    launch(d,F+'transfer_textures.py')
    photos={}
    from PIL import Image
    for suffix in ['BaseColor','Normal','ORM']:
        n='Textures/'+TEX+'_'+suffix+'.png'
        x=np.array(Image.open(d/F/n));y=np.array(Image.open(src(R+n)))
        delta=np.abs(x.astype(int)-y.astype(int))
        photos[suffix]=dict(pixels=np.prod(x.shape[:2]).item(),unequal=int((delta>0).sum()),max=int(delta.max()),sha=sha(d/F/n))
    print(photos,flush=True)
    req(not any(r['unequal'] for r in photos.values()),'PBR drift')
    only(dict(textures=photos,regions=read(d/F/'texture_recipe.json')['regions']),d,pins)
def torch(d):
    files=[S+'ArmSupportV13/grip-surfaces.json',T+'HearthWrapR7/author_torch.py',T+'StaffGripR6/HandheldTorch_StaffGrip.blend','SourceAssets/CommonHammerGrips20261014/BuildV1/Textures/T_HammerGrip_Leather_BaseColor.png']
    pins=copy(d,files)
    root=local(d,T+'HearthWrapR7/');(root/'Export').mkdir()
    launch(d,T+'HearthWrapR7/author_torch.py',True)
    fit=read(root/'Export/fit.json');req(fit==read(src(T+'HearthWrapR7/Export/fit.json')),fit)
    result={p.name:fbx(p,src(T+'HearthWrapR7/Export/'+p.name))for p in (root/'Export').glob('*.fbx')}
    req(len(result)==2,result)
    only(dict(fit=fit,meshes=result),d,pins)
def shield(d):
    script=U+'author_buckler_serrated_rim.py'
    s=text(src(script));s=s[:s.index('    all_objs = [wood_src')]+ '\nmain()\n'
    wood=re.findall(r'= MOD_DIR / "([^"]+[.]fbx)"',s)[:-1]
    tx=re.findall(r'(MAT_)?TEX_DIR / "(T_WoodenBuckler_[^"]+[.]png)"',s)
    files=[script]+[U+'Modules/'+n for n in wood]+[U+'Textures/'+('Materials/'if extra else'')+n for extra,n in tx]
    pins=copy(d,files)
    s=re.sub(r'^ROOT = Path\(r".*?"\)',r'ROOT = Path(__file__).resolve().parent',s,flags=re.M)
    s=re.sub(r'^REVIEW_DIR = Path\(r".*?"\)',r'REVIEW_DIR = ROOT',s,flags=re.M)
    req('D:'not in s and 'F:'not in s,'absolute output')
    (d/script).write_text(s,encoding='utf8')
    launch(d,script,True)
    n=U+'Modules/SM_WoodenBuckler_Rim_Serrated.fbx'
    only(dict(rim=fbx(d/n,src(n))),d,pins)
KM='SourceAssets/KukriModules20261026/'
KD='FData/ArtProduction/SourceAssets/Weapons/CrystalDagger20261206/'
def kukri(d):
    pins=copy(d,[K+'Kukri_Editable.blend',KM+'author_modules.py',K+'author_kukri_equip.py',K+'fit_equip.py'])
    launch(d,KM+'author_modules.py',True)
    parts=read(d/KM/'modules.json')['parts']
    ref=read(src(KM+'modules.json'))['parts']
    req(set(parts)==set(ref)and len(ref)==4,parts)
    for name,t in parts.items():
        req(all(t[k]==ref[name][k] for k in ('mesh','origin_cm','triangles')),name)
        n=KM+'Export/'+Path(t.pop('fbx')).name
        t['compare']=fbx(d/n,src(n))
    # The old disposable ue_sword_dump is absent. The draw-camera author is
    # independent from the IK solver, so stage exactly the required functions.
    import ast
    out='Source/FPSGAME/Weapons/Kukri/KukriDrawRhythm.h'
    (d/out).parent.mkdir(parents=True)
    code=['from pathlib import Path','import math','P=Path(__file__).resolve().parent']
    for name in ('fit_equip.py','author_kukri_equip.py'):
        for node in ast.parse(text(d/K/name)).body:
            if isinstance(node,ast.Assign)and ast.unparse(node.targets[0])in ('LENGTH','TR','TC','FPS','HEADER') or isinstance(node,ast.FunctionDef)and node.name in ('smooth','camera_v3','write_header'):
                code.append(ast.unparse(node))
    (d/K/'clock.py').write_text('\n'.join(code+['write_header()']),encoding='utf8')
    launch(d,K+'clock.py')
    req(text(d/out)==text(src(out)),'camera')
    only(dict(parts=parts,header_sha256=sha(d/out),samples=97,rate=120),d,pins)
def dagger(d):
    n='Tools/Weapons/CrystalDagger20261206/author_dagger.py'
    pins=copy(d,[n,KD+'Original/Meshy_AI_Moonfang_20261206_texture_remesh_quad.glb'])
    launch(d,n,True)
    model=read(local(d,KD+'model.json'));reference=read(src(KD+'model.json'))
    stamps={}
    for k,v in model['textures'].items():
        q=src(KD+'Textures/'+Path(reference['textures'][k]).name)
        req(sha(Path(v))==sha(q),q);stamps[k]=sha(q)
    req({k:v for k,v in model.items()if k!='textures'}=={k:v for k,v in reference.items()if k!='textures'},model)
    model['textures']=stamps
    n=KD+'Export/SM_CrystalDagger.fbx'
    only(dict(geometry=model,base=fbx(local(d,n),src(n))),d,pins)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('job');ap.add_argument('part',choices=['book','steel','torch','shield','kukri','dagger']);a=ap.parse_args()
    req(re.fullmatch('[a-zA-Z0-9_-]{1,44}',a.job),a.job)
    folder=WORK/a.job;req(folder.resolve()==folder,folder)
    globals()[a.part](folder)
