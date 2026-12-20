"""Store this game's recipe, source deltas and receipts without moving production packages."""
from prepare import *
import difflib
target=art/tool.name
before=target/'Before'
def cp(p,d):
    d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d)
files=[]
for p in sorted(before.rglob('*')):
    if not p.is_file():continue
    rel=p.relative_to(before)
    current=project/'Source/FPSGAME'/rel
    after=target/'After'/rel
    cp(current,after)
    delta=difflib.unified_diff(p.read_text('utf-8-sig').splitlines(True),after.read_text('utf-8-sig').splitlines(True),fromfile='a/Source/FPSGAME/'+rel.as_posix(),tofile='b/Source/FPSGAME/'+rel.as_posix(),n=4)
    files.extend(delta)
(target/'integration.patch').write_text(''.join(files),encoding='utf8')
for p in tool.iterdir():
    if p.suffix in ('.py','.ps1','.md'):cp(p,target/'Tools'/tool.parent.name/tool.name/p.name)
cp(project/'Tools/GModMotion/inventory.py',target/'Tools/GModMotion/inventory.py')
for name in ['published.json','curves.json','ue_import.json']:cp(batch/name,target/'Receipts'/name)
for name in ['install.log','build_receipt.json']:
    if (work/name).is_file():cp(work/name,batch/name)
build=None
if (work/'build_receipt.json').is_file():
    build=json.loads((work/'build_receipt.json').read_text('utf-8-sig'))
    log=Path(build['log']);cp(log,batch/log.name)
    cp(work/'build_receipt.json',target/'Receipts/build_receipt.json')
info=dict(revision=tool.name,source=src.as_posix(),master='DW715_Basilisk_R2.blend',game='/Game/Weapons/DanWesson715/BasiliskR2',content_storage='F:/FPSGAMEData/Content',runtime_tested=False,build=build,console=None,nas='pending',
          files={p.relative_to(target).as_posix():digest(p)for p in sorted(target.rglob('*')) if p.is_file() and p.name!='GameR1.json'})
for d in (batch,target):(d/'GameR1.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),'utf8')
print('Archived',target)
