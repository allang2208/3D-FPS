"""Keep the code changes, 88 ground-contact packages, and production ledger together."""
from pathlib import Path
from audio import tool,project,art,batch,work
import json,shutil,difflib,hashlib
def cp(p,d):
    d.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(p,d)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
before=art/'Before'
files=[v.relative_to(before) for v in before.rglob('*.cpp')]
files+=[Path('Weapons/RevolverCaseSubsystem.h'),Path('Weapons/RevolverCaseSubsystem.cpp')]
patch=[]
for rel in sorted(files):
    old=before/rel;dst=art/'After'/rel
    cp(project/'Source/FPSGAME'/rel,dst)
    patch.extend(difflib.unified_diff(old.read_text('utf-8-sig').splitlines(True) if old.exists() else [],dst.read_text('utf-8-sig').splitlines(True),
        fromfile='a/Source/FPSGAME/'+rel.as_posix() if old.exists() else '/dev/null',tofile='b/Source/FPSGAME/'+rel.as_posix(),n=4))
(art/'GameR4.patch').write_text(''.join(patch),encoding='utf8')
for p in tool.iterdir():
    if p.suffix in ('.md','.py','.ps1'):cp(p,art/'Tools'/tool.name/p.name)
cp(project/'Tools/GModMotion/inventory.py',art/'Tools/GModMotion/inventory.py')
for p in work.glob('build_receipt*.json'):
    cp(p,batch/p.name)
    q=Path(json.loads(p.read_text('utf-8-sig'))['log'])
    cp(q,batch/q.name)
for n in ('published.json','ue_import.json','build_receipt.json'):cp(batch/n,art/'Receipts'/n)
cp(work/'install.log',batch/'install.log')
info=dict(name=tool.name,version='GameR4',game='/Game/Weapons/DanWesson715/CaseImpactR4',
          build=json.loads((work/'build_receipt.json').read_text('utf-8-sig')),nas='pending',tested_in_game=False,
          files={p.relative_to(art).as_posix():sha(p)for p in sorted(art.rglob('*')) if p.is_file() and p.name!='GameR4.json'})
for dest in (batch,art):(dest/'GameR4.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf8')
print('Revolver drops and ground-contact audio',art,batch)
