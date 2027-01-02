"""Private project materialization for the three stove authoring routes."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.dont_write_bytecode=True
ROOT=HERE.parents[4]
FBX=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207")
CG=ROOT/'Tools/CookingWorkbench'
VILLAGE=ROOT/'Tools/WorldGeneration/VillageTavern'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
WORK=ROOT/'Work/CookStove-01a2cd38'
FROOT=Path('F:/FPSGAMEData')
PROPS='SeasoningsAndDish'
GROUPS={'BENCH':['CookingWorkbench_V2','CookingWorkbench_V2_CleanStage'],
        'HEAT':['CookingWok','CookingSpatula','CookingHeatDialBase','CookingHeatLever','CookingKnife'],
        'POTS':['CookingStewPot','CookingStewLid','CookingBrothSurface','CookingClayPot','CookingClayPotLid','CookingHourglassFrame','CookingHourglassSandLower','CookingHourglassSandUpper','CookingHourglassStream']}
NAMES={k:['SM_'+p for p in items]for k,items in GROUPS.items()}

def require(cond,msg):
    if not cond:
        raise RuntimeError(msg)

def sha(f):
    with f.open('rb')as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def load(p):return json.loads(p.read_bytes())
def save(p,obj):
    with p.open('x',encoding='utf8')as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)

def sources(group):
    inputs=[VILLAGE/'Upgrade20261130/kit_core.py',VILLAGE/'PolishV2_20261201/build_v2_joinery_and_beds.py',
            VILLAGE/'PolishV2_20261201/build_v2_1f_kit.py']
    if group=='BENCH':
        script=CG/'author_cooking_workbench_v2.py'
        inputs += [script]+[Path(x)for x in re.findall(r'Path\(r"([^"]+\.fbx)"\)',script.read_text(encoding='utf8'))]
        require(len(inputs)==15,inputs)
    else:inputs.append(CG/'author_cooking_props_and_stage.py')
    if group=='POTS':
        for file in ('author_claypot_and_soup','author_cooking_hourglass','author_aaa_seasonings_and_dish',
                     'author_egg_and_tomato_eggs','author_heightmap_dishes'):
            inputs.append(CG/(file+'.py'))
        inputs+=sorted((FBX/PROPS/'ClayPotAndSoup').glob('*.png'))
        inputs+=sorted((FBX/PROPS/'Hourglass').glob('*.png'))
        inputs+=sorted((FBX/PROPS/'Textures').glob('T_Cook_FoodDish_*.png'))
    for f in inputs:
        require(f.is_file()and f.resolve()==f,f)
    edition=dict(id='CK-'+group+'-R01',models=NAMES[group],blender=sha(BLENDER),
                 sources={f.as_posix():sha(f)for f in inputs},
                 worker=sha(HERE/'worker.py'))
    if group=='BENCH':
        edition['editable']=sha(FBX/'Blends/CookingWorkbench_V2.blend')
        edition['master_exporter']=sha(HERE/'master.py')
    return edition

def local_path(folder,p):
    return folder/'Project'/p.relative_to(ROOT) if p.is_relative_to(ROOT) else folder/'F'/p.relative_to(FROOT)

def local_prop(p,output):
    # These fixtures supply geometry, vertex data and slot names. The generator
    # replaces their material nodes. Do not let Blender seek original image files.
    import types
    package=types.ModuleType('io_scene_fbx')
    package.__path__=[str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
    sys.modules['io_scene_fbx']=package
    from io_scene_fbx.parse_fbx import parse
    def strings(node):
        for x in node.props:
            if isinstance(x,bytes):
                yield x
        for child in node.elems:
            yield from strings(child)
    def foreign(path):
        return bool(re.match(rb'^[A-Za-z]:[\\/]',path) or path.startswith((b'/',b'\\')) or b'..' in path.replace(b'\\',b'/').split(b'/'))
    tree,version=parse(str(p))
    paths=set(q for q in strings(tree) if foreign(q))
    blob=p.read_bytes()
    names={}
    for q in sorted(paths):
        require(q.lower().endswith((b'.png',b'.jpg',b'.jpeg',b'.blend')) or q==b'/foobar.fbx',(p,q[:100]))
        name=q.replace(b'\\',b'/').rsplit(b'/',1)[1]
        # Equal-length local strings preserve all FBX offsets and numeric streams.
        alias=b'_'*(len(q)-len(name))+name
        require(q in blob and not (output.parent/alias.decode()).exists(),q)
        blob=blob.replace(q,alias)
        names[q.decode()]=alias.decode()
    with output.open('xb') as f:
        f.write(blob)
    local,rev=parse(str(output))
    require(rev==version and not any(foreign(q)for q in strings(local)),output)
    return names

def local_script(folder,p):
    text=p.read_text(encoding='utf-8-sig')
    text=text.replace(ROOT.as_posix(),(folder/'Project').as_posix()).replace(FROOT.as_posix(),(folder/'F').as_posix())
    if p.name=='author_cooking_workbench_v2.py':
        text=text.replace('bpy.ops.import_scene.fbx(filepath=str(fbx_path))','bpy.ops.import_scene.fbx(filepath=str(fbx_path),use_image_search=False)')
    if p.name=='author_claypot_and_soup.py':
        a=text.index('    H_soup = np.load')
        b=text.index('    SPECS = [',a)
        text=text[:a]+text[b:]
        a=text.index('        ("SM_CookingPiece_Veggie",')
        b=text.index('    ]',a)
        text=text[:a]+text[b:]
        a=text.index('                for qa_path,')
        b=text.index('        manifest["assets"]',a)
        text=text[:a]+text[b:]
    if p.name=='author_cooking_hourglass.py':
        a=text.index('    # 1. Render 4 visual QA states')
        b=text.index('    # 2. Export all',a)
        text=text[:a]+text[b:]
    return text

def run(group,stage,label):
    require(Path.cwd()==ROOT and stage in ('trial','official')and re.fullmatch('[a-zA-Z0-9_-]{1,50}',label),label)
    path=WORK/label/group
    require(path.resolve()==path and not path.exists(),path)
    spec=HERE.parent/group/'entry.json'
    plan=sources(group)
    if stage=='official' or spec.exists():
        require(load(spec)==plan,'Source revisions differ from the registered edition')
    for q in ('tmp','conf'): (path/q).mkdir(parents=True)
    original={}
    rebound={}
    for f,expected in plan['sources'].items():
        p=Path(f)
        out=local_path(path,p)
        out.parent.mkdir(parents=True,exist_ok=True)
        if p.suffix=='.py':
            with out.open('x',encoding='utf8')as file:file.write(local_script(path,p))
        elif p.suffix=='.fbx':
            rebound[f]=local_prop(p,out)
        else:
            with out.open('xb')as file:file.write(p.read_bytes())
            require(sha(out)==expected,p)
        original[out.relative_to(path).as_posix()]=sha(out)
    (path/'worker.py').write_bytes((HERE/'worker.py').read_bytes())
    env={**os.environ,'TEMP':str(path/'tmp'),'TMP':str(path/'tmp'),'BLENDER_USER_RESOURCES':str(path/'conf'),
         'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'1'}
    cmd=[str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec','-t','2','--python-exit-code','5','--python',str(path/'worker.py'),'--',group]
    with (path/'build.log').open('xb')as log:
        sub=subprocess.run(cmd,cwd=path,env=env,stdout=log,stderr=subprocess.STDOUT,
                           creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    require(sub.returncode==0,path/'build.log')
    if group=='BENCH' and stage=='official':
        area=path/'ReadMaster/Scene/Blends'
        area.mkdir(parents=True)
        for p,h in ((FBX/'Blends/CookingWorkbench_V2.blend',plan['editable']),
                    (HERE/'master.py',plan['master_exporter'])):
            require(p.resolve()==p and sha(p)==h,p)
            shutil.copyfile(p,area/p.name)
            require(sha(area/p.name)==h,p)
        settings=path/'ReadMaster/settings'
        settings.mkdir()
        env.update(TMP=str(settings),TEMP=str(settings),BLENDER_USER_RESOURCES=str(settings))
        with (area/'author.log').open('xb')as log:
            subprocess.run(cmd[:cmd.index('--python')]+['--python',str(area/'master.py')],cwd=area,
                           env=env,stdout=log,stderr=subprocess.STDOUT,check=True,
                           creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    require(sources(group)==plan,'Inputs changed during rebuild')
    result=dict(id=plan['id'],stage=stage,inputs=plan,cmd=cmd,source_copy=original,remappedDonorImages=rebound,trace=load(path/'trace.json'),
                group=group,at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),ueRun=False)
    save(path/'producer.json',result)
    print('production',path,flush=True)
    from compare import assess
    assess(path,result)

if __name__=='__main__':run('BENCH',*sys.argv[1:])
