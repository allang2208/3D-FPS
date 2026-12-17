"""Publish only new signature meshes, finishes and the two icon variants."""
from pathlib import Path
import hashlib,json,shutil
root=Path(__file__).resolve().parents[2]
w=root/'Work/ASH12SignatureParts_20261217'
stage=Path('F:/FPSGAMEData/ArtProduction/ASH12SignatureParts_20261217/Stage')/'Content'
rec=json.loads((w/'Records/import.json').read_text(encoding='utf8'))
dest=root/'Content'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
paths={}
for name,item in rec.items():
 rel=name.removeprefix('/Game/').split('.')[0]
 if not rel.startswith(('Weapons/ASH12/Signature_20261217/','ColdSteelData/AttachmentIcons20260913/ue_ash12_','ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_ash12_')):
  raise ValueError(name)
 for suffix in ('.uasset','.ubulk','.uexp','.png'):
  r=rel+suffix
  file=stage/r
  if not file.is_file():
   if suffix=='.uasset':raise FileNotFoundError(file)
   continue
  paths[r]=sha(file)
  if (dest/r).exists() and sha(dest/r)!=paths[r]:raise FileExistsError('Concurrent asset '+str(dest/r))
for r in paths:
 f=dest/r
 if f.exists():continue
 f.parent.mkdir(exist_ok=True,parents=True)
 with (stage/r).open('rb') as src,f.open('xb') as out:shutil.copyfileobj(src,out)
(w/'Records/installed.json').write_text(json.dumps(paths,indent=2),encoding='utf8')
print('Installed packages',len(rec),'files',len(paths))
