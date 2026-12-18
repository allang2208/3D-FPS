"""Publish only the new skeletal-stock library and its shared workbench card."""
from pathlib import Path
import hashlib,sys,shutil,os,json
t=Path(__file__).resolve().parent;root=t.parents[2]
prod=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name/t.name
stage=prod/'Stage'
review=Path('F:/FPSGAMEData/ArtReviews')/t.parent.name/t.name
review.mkdir(parents=True,exist_ok=True)
s=json.loads((prod/'saved.json').read_text())
profiles=json.loads((prod/'profiles.json').read_text())
assert s['meshes'].keys()==profiles.keys()
for k,row in profiles.items():
 assert s['meshes'][k]['path'].split('.')[0]==row['mesh'] and s['meshes'][k]['lods']==4,k
files=[]
for obj in s['packages']:
 if not obj.startswith(('/Game/Weapons/SkeletonFamily20261218/','/Game/ColdSteelData/AttachmentIcons20260913/')):raise RuntimeError(obj)
 rel=Path('Content')/(obj[6:].split('.')[0]+'.uasset')
 files.append(rel)
 if 'AttachmentIcons' in obj:files.append(rel.with_suffix('.png'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
prev=prod/'release.json'
last=json.loads(prev.read_text())['files'] if prev.exists() else {}
items={}
for rel in files:
 src=stage/rel;dst=root/rel;backup=prod/'Before'/rel
 if not src.exists():raise RuntimeError(str(src))
 old=digest(dst) if dst.exists() else ''
 if old and rel.name not in ('stock_skeleton.png','stock_skeleton.uasset') and old not in (digest(src),last.get(rel.as_posix())):raise RuntimeError('Already exists '+str(rel))
 if rel.name in ('stock_skeleton.png','stock_skeleton.uasset') and old and not backup.exists():
  backup.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dst,backup)
 items[rel.as_posix()]=digest(src)
for rel in files:
 src=stage/rel;dst=root/rel;dst.parent.mkdir(parents=True,exist_ok=True)
 if dst.exists() and digest(dst)==items[rel.as_posix()]:continue
 tmp=dst.with_suffix(dst.suffix+'.skf_stage')
 shutil.copyfile(src,tmp);os.replace(tmp,dst)
shutil.copy2(stage/'Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/stock_skeleton.png',review/'Card.png')
prev.write_text(json.dumps(dict(files=items,variants=s['meshes']),indent=2))
print('PUBLISHED',len(items),'files for',len(profiles),'profiles')
