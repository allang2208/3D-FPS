"""Preserve just the modified draw/holster entry points and the editor build receipt."""
from pathlib import Path
import json,os,hashlib,shutil,difflib
tool=Path(__file__).resolve().parent;project=tool.parents[1]
work=project/'Work'/tool.name
production=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
out=production/'SourceAssets/Weapons'/tool.name;batch=production/tool.name/'R1'
before=out/'Before';patch=[]
def copy(p,d):
    d.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(p,d)
for p in sorted(before.rglob('*.cpp')):
    rel=p.relative_to(before);target=out/'After'/rel
    copy(project/'Source/FPSGAME'/rel,target)
    patch.extend(difflib.unified_diff(p.read_text('utf-8-sig').splitlines(True),target.read_text('utf-8-sig').splitlines(True),
        fromfile='a/Source/FPSGAME/'+rel.as_posix(),tofile='b/Source/FPSGAME/'+rel.as_posix(),n=4))
(out/'WeaponDrawHandoff.patch').write_text(''.join(patch),encoding='utf8')
for p in tool.iterdir():
    if p.suffix in ('.ps1','.md','.py'):copy(p,out/'Tools'/tool.name/p.name)
for p in work.glob('build_receipt*.json'):
    log=Path(json.loads(p.read_text('utf-8-sig'))['log'])
    copy(log,batch/log.name);copy(p,batch/p.name)
receipt=json.loads((work/'build_receipt.json').read_text('utf-8-sig'))
data=dict(name=tool.name,revision='R1',build=receipt,runtime_tested=False,nas='pending',
          files={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob('*')) if p.is_file() and p.name!='R1.json'})
for d in (batch,out):(d/'R1.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
print('Snapshot',out,batch)
