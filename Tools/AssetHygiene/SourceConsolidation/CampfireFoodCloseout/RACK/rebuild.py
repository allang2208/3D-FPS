"""Produce current rack and food FBXs in a new workspace, then independently compare saved references."""
from pathlib import Path
import hashlib,sys,re,subprocess,json,os,shutil,datetime
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
LIB=HERE.parent
DEPS=LIB.parent/'WeaponCloseout'
sys.path.insert(0,str(DEPS))
import blocks
ART=ROOT/'SourceAssets'
COOK=ART/'CampfireCooking20261014'
RACK=COOK/'RackSource/Campfire_RoastingRack'
RAW=ART/'RawChickenLeg20261014'
SPOIL=ART/'SpoiledFood20261016'
CONTENT=ROOT/'Content'
CHICK=CONTENT/'Items/Consumables/ChickenLeg20261014'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
WORK=ROOT/'Work/RoastRack-01a2cd38'
def sha(f):
    with f.open('rb')as s:return hashlib.file_digest(s,'sha256').hexdigest()
def save(f,x):
    with f.open('x',encoding='utf8')as s:json.dump(x,s,indent=2,ensure_ascii=False)
def load(f):return json.loads(f.read_bytes())
def need(ok,detail):
    if not ok:raise ValueError(detail)
def inputs(tag):
    files=[HERE/'producer.py']
    if tag=='RACK':
        files.extend([RACK/'Campfire_RoastingRack_Editable.blend',RACK/'scripts/export.py',COOK/'prepare_assets.py',COOK/'prepare_rack_preview.py',
                      RACK/'SM_Campfire_RoastSupports.fbx',RACK/'SM_Campfire_RoastSpit.fbx'])
    elif tag=='CHICKEN':
        files.extend([RAW/'RawChickenLeg_Editable.blend',COOK/'Prepared/roasted_chicken_leg_Icon.blend'])
        files.extend(sorted(RAW.glob('T_RawChickenLeg_*.png')))
        # Original AO JPEG is the fifth source. The studio already contains the other four.
        files.append(CHICK/'Roasted/T_RoastedChickenLeg_AO.uasset')
    elif tag=='SPOIL':
        files.append(SPOIL/'SpoiledFood_Editable.blend')
        files.extend(sorted(SPOIL.glob('T_SpoiledFood_*.png')))
    else:raise ValueError(tag)
    return dict(id='CF-'+tag+'-R01',files={f.relative_to(ROOT).as_posix():sha(f)for f in files},blender=sha(BLENDER))
def prepare(base,entry):
    for d in ('Prepared','Textures','tmp','settings'):
        (base/d).mkdir(parents=True)
    jpg={}
    for key,h in entry['files'].items():
        file=ROOT/key
        physical=file.resolve()
        need(physical==(CONTENT.resolve()/file.relative_to(CONTENT) if file.is_relative_to(CONTENT)else file),file)
        need(sha(file)==h,file)
        if file.suffix=='.uasset':
            # Original JPEG payloads are preserved verbatim in this UE revision.
            data=file.read_bytes()
            block,=blocks.blocks(data)
            source=b''.join(blocks.decode(data,block))
            refs=set(re.findall(rb'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([^"]+)"',data))
            (src,md5),=refs
            name=Path(src.decode()).name
            need(source.startswith(b'\xff\xd8\xff') and hashlib.md5(source).hexdigest()==md5.decode().lower(),file)
            dest=base/'Textures'/name
            with dest.open('xb')as out:out.write(source)
            jpg[file.stem]=dict(originalPath=src.decode(),relative=dest.relative_to(base).as_posix(),channel=file.stem.split('_')[-1],
                                md5=md5.decode().lower(),sourceSHA=sha(dest),slot='M_RoastedChickenLeg')
        else:
            dest=base/file.relative_to(COOK) if file.is_relative_to(RACK) else base/file.name
            if file.suffix=='.png':dest=base/'Textures'/file.name
            dest.parent.mkdir(parents=True,exist_ok=True)
            need(not dest.exists(),dest)
            shutil.copyfile(file,dest)
            need(sha(dest)==h,file)
    return jpg
def run(tag,stage,batch):
    need(ROOT==Path.cwd() and stage in ('trial','official')and re.fullmatch('[A-Za-z0-9_-]+',batch),batch)
    job=WORK/(tag+'-'+batch)
    entry=LIB/tag/'inputs.json'
    need(job.resolve()==job and not job.exists(),job)
    spec=inputs(tag)if stage=='trial'else load(entry)
    need(inputs(tag)==spec,'Input drift')
    box=job/'isolated'
    jpg=prepare(box,spec)
    cmd=[str(BLENDER),'-b','--factory-startup','-t','2','--offline-mode','--disable-autoexec','--python-exit-code','13','--python',str(box/'producer.py'),'--',tag]
    with (job/'production.log').open('xb')as out:
        status=subprocess.run(cmd,cwd=box,stdout=out,stderr=subprocess.STDOUT,
            env={**os.environ,'TEMP':str(box/'tmp'),'TMP':str(box/'tmp'),'BLENDER_USER_RESOURCES':str(box/'settings'),'PYTHONDONTWRITEBYTECODE':'1'},
            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    need(status.returncode==0,job/'production.log')
    save(job/'execution.json',dict(command=cmd,stage=stage,id=spec['id'],inputs=spec,result=load(box/'generated.json'),jpeg=jpg))
    from compare import validate
    result=validate(tag,box,jpg)
    save(box/'source-map.json',dict(id=spec['id'],bindings=result['textures'],
          models={k:dict(relative='Prepared/'+k+'.fbx',slots=v['materials'],sha256=v['output'])
                  for k,v in result['meshes'].items()},
          textureRoot='Textures',sourceFBXRecovered=False if tag=='CHICKEN'else None))
    need(inputs(tag)==spec,'Source changed during production')
    if not entry.exists() and stage=='trial':save(entry,spec)
    need(load(entry)==spec,entry)
    tools={f.relative_to(ROOT).as_posix():sha(f)for f in [entry,LIB/tag/'rebuild.py',HERE/'rebuild.py',HERE/'producer.py',HERE/'compare.py',DEPS/'blocks.py',DEPS/'mesh_layers.py']}
    save(job/'evidence.json',dict(id=spec['id'],stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
            entry=entry.as_posix(),tools=tools,inputs=spec,production=load(job/'execution.json'),comparison=result,ueRun=False,iconRendered=False))
    print(tag,stage,job/'evidence.json')
if __name__=='__main__':
    sys.path.insert(0,str(HERE))
    run('RACK',*sys.argv[1:])
