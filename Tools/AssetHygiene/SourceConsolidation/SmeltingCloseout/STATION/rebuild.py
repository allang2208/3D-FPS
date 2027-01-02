"""Independent station production and offline comparison against current FBX and UE editor mesh."""
from pathlib import Path
import datetime, hashlib, json, os, re, shutil, subprocess, sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
WORK=ROOT/'Work/SmeltStation-01a2cd38'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
V3=Path('SourceAssets/CastingStation20260926/AnvilReferenceV3/Authored')
V5=Path('SourceAssets/CastingStationRealism20260927')
MOTION=V5/'Authored/Forge_Quench_Motion.blend'
UE=Path('Content/Props/CastingStation20260926')
SLOTS={'STATION':['CastingStation','CastingStationBareRack','BlacksmithTongs',
                  'RackTongs','RackHammer','RackFile','RackPoker','CastingAnvil'],
       'QUENCH':['CoolingBarrel','CoolingWater']}

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def require(flag,message):
    if not flag: raise ValueError(message)

def save(p,o):
    with p.open('x',encoding='utf8') as f:json.dump(o,f,ensure_ascii=False,indent=2)

def spec(tag):
    inputs=[V3/'CastingStation_AnvilReference_Source.blend',V3/'manifest.json',
            V5/'author_geometry.py',V5/'author_tool_rack.py']
    if tag=='QUENCH':
        inputs.extend(map(Path,['Tools/Forging/author_quench_motion.py','Tools/Forging/forge_arm_pose.py',
            'SourceAssets/ForgeInteraction20260927/ForgeTools_V7_Grasp.blend',
            'SourceAssets/ModularOutfit20260925/BarePalmV7/M4_original.json','Content/ColdSteelData/forge-grip.json']))
    return dict(id='SMT-'+tag+'-R01',blender=sha(BLENDER),producer=sha(HERE/'produce.py'),
                files={f.as_posix():sha(ROOT/f) for f in inputs})

def launch(box,mode,log,extra=()):
    cmd=[str(BLENDER),'-b','--factory-startup','-t','2','--offline-mode','--disable-autoexec',
         '--python-exit-code','13','--python-expr',"import bpy; bpy.context.preferences.filepaths.file_preview_type='NONE'",
         '--python',str(box/('motion.py' if mode=='inspect' else 'produce.py')),'--',*extra,mode]
    with log.open('xb') as f:
        result=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,cwd=box,
            env={**os.environ,'TEMP':str(box/'tmp'),'TMP':str(box/'tmp'),
                 'USERPROFILE':str(box/'settings'),'HOME':str(box/'settings'),
                 'BLENDER_USER_RESOURCES':str(box/'settings'),'PYTHONDONTWRITEBYTECODE':'1'},
            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    require(result.returncode==0,log)

def copy(src,dst,digest):
    require(src.is_file() and sha(src)==digest,src)
    dst.parent.mkdir(exist_ok=True,parents=True)
    require(dst.resolve()==dst and not dst.exists(),dst)
    shutil.copyfile(src,dst)
    require(sha(dst)==digest,dst)

def produce(tag,stage,batch):
    require(ROOT==Path.cwd() and tag in SLOTS and stage in ('trial','official') and
            re.fullmatch(r'[A-Za-z0-9_-]+',batch),batch)
    job=WORK/(tag+'-'+batch)
    require(job.resolve()==job and not job.exists(),job)
    entry=HERE.parent/tag/'inputs.json'
    approved=spec(tag) if stage=='trial' else json.loads(entry.read_bytes())
    require(spec(tag)==approved,'master fingerprint changed')
    box=job/'isolated'
    for name in ('tmp','settings'): (box/name).mkdir(parents=True)
    copy(HERE/'produce.py',box/'produce.py',approved['producer'])
    for path,h in approved['files'].items():
        p=ROOT/path
        expected=((ROOT/'Content').resolve()/p.relative_to(ROOT/'Content')
                  if p.is_relative_to(ROOT/'Content') else p)
        require(p.resolve()==expected,p)
        copy(p,box/path,h)
    save(job/'staged.json',approved)
    launch(box,tag,job/'export.log')
    if tag=='QUENCH':
        launch(box,'MOTION',job/'bake.log')
    return job,approved,entry

def run(tag,stage,batch):
    sys.path.insert(0,str(HERE))
    import source_compare as cmp
    job,approved,entry=produce(tag,stage,batch)
    box=job/'isolated'
    code={HERE/'produce.py',HERE/'rebuild.py',HERE/'source_compare.py',
          cmp.DEPS/'blocks.py',cmp.DEPS/'mesh_layers.py',cmp.FBX/'compare.py'}
    proven={ROOT/f for f in approved['files']}
    report={}
    layers={}
    for part in SLOTS[tag]:
        name='SM_'+part
        report[name]=cmp.check(name,box,proven,layers)
    links=cmp.consumers(tag,box,proven)
    details={}
    if tag=='QUENCH':
        script=entry.parent/'motion.py'
        code.add(script)
        proven.add(ROOT/MOTION)
        checkdir=job/'inspect'
        for name in ('tmp','settings'):(checkdir/name).mkdir(parents=True)
        for name,file in [('motion.py',script),('approved.blend',ROOT/MOTION),('baked.blend',box/MOTION)]:
            copy(file,checkdir/name,sha(file))
        launch(checkdir,'inspect',job/'inspect.log')
        details=json.loads((checkdir/'compared.json').read_bytes())
        require(all(row['exact']==row['channels'] for row in details['objects'].values()),details)
        require('OBJECT/SM_ForgeBlank2' in details['objects'],details)
    require(spec(tag)==approved,'input drift')
    painted=entry.parent/'published-colors.json'
    # Engine data are compared after production. Never pass them back to Blender.
    for file,data in [(painted,layers),(entry,approved)]:
        if stage=='trial' and not file.exists():save(file,data)
        require(json.loads(file.read_bytes())==data,file)
        code.add(file)
    save(job/'evidence.json',dict(id=approved['id'],stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
            inputs=dict(files={p.resolve().as_posix():sha(p) for p in sorted(proven)},masters=approved),
            tools={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(code)},
            comparison=report,consumers=links,motion=details,ueRun=False,gameplayTested=False))
    print(tag,stage,job/'evidence.json',flush=True)

if __name__=='__main__':run(*sys.argv[1:])
