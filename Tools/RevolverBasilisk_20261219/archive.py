"""Store the 715 / RSh-12 motion changes and their existing UE asset dependencies."""
from pathlib import Path
import json,os,hashlib,difflib,shutil
tool=Path(__file__).resolve().parent
project=tool.parents[1]; work=project/'Work'/tool.name
source=project/'Source/FPSGAME'
production=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
out=production/'SourceAssets/Weapons'/tool.name
batch=production/tool.name/'GameR2'
batch.mkdir(exist_ok=True,parents=True)
def cp(p,d):
    d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d)
def digest(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
before=out/'Before'
tracked=[f.relative_to(before) for f in before.rglob('*') if f.is_file()]
tracked.append(Path('Weapons/RevolverBasiliskFit.h'))
blocks=[]
for rel in sorted(tracked):
    p=source/rel;original=before/rel
    cp(p,out/'After'/rel)
    old=original.read_text('utf-8-sig').splitlines(True) if original.exists() else []
    blocks.extend(difflib.unified_diff(old,p.read_text('utf-8-sig').splitlines(True),
        fromfile='a/Source/FPSGAME/'+rel.as_posix() if old else '/dev/null',
        tofile='b/Source/FPSGAME/'+rel.as_posix(),n=4))
(out/'GameR2.patch').write_text(''.join(blocks),encoding='utf8')
for p in tool.iterdir():
    if p.suffix in ('.py','.md','.ps1'):cp(p,out/'Tools'/tool.name/p.name)
for p in work.glob('dual_?.npz'):cp(p,out/'MotionSource'/p.name)
for p in work.glob('build_receipt*.json'):
    r=json.loads(p.read_text('utf-8-sig'))
    cp(p,batch/p.name);cp(Path(r['log']),batch/Path(r['log']).name)
cp(work/'build_receipt.json',out/'build_receipt.json')
rec=json.loads((work/'build_receipt.json').read_text('utf-8-sig'))
info={'revision':'GameR2','upstream':'DW715_Basilisk_20261219/GameR1','target':'FPSGAMEEditor',
      'build':rec,'runtime_tested':False,'NAS':'pending',
      'reused_packages':['/Game/Weapons/DanWesson715/BasiliskR2','/Game/Weapons/DanWesson715/RecordedAudio20260914',
         '/Game/Weapons/PistolDualWield20260914/DW715','/Game/Weapons/RSH12/Native71520261003',
         '/Game/Weapons/RSH12/Foregrips20261004/Profiles'],
      'files':{p.relative_to(out).as_posix():digest(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name!='GameR2.json'}}
for d in (batch,out):(d/'GameR2.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
print('Stored',out,batch,len(tracked))
