"""Copy new 725 production files to the registered art root. Never overwrite a previous release."""
from comp import *
import shutil
root=AP/HERE.name
record={}
def retain(path,dest):
    if not path.is_file():raise FileNotFoundError(path)
    dest.parent.mkdir(exist_ok=True,parents=True)
    digest=sha(path)
    if not dest.is_file():shutil.copy2(path,dest)
    elif sha(dest)!=digest:raise RuntimeError('Changed archive file '+str(dest))
    record[str(dest.relative_to(root))]=dict(bytes=path.stat().st_size,sha256=digest)
for path in OUT.rglob('*'):
    if path.is_file() and path.suffix.lower() in {'.fbx','.blend','.json','.png','.npz'}:
        retain(path,root/'Source'/path.relative_to(OUT))
for path in (W/'Before'/'Catalog').glob('*.json'):retain(path,root/'Before/Catalog'/path.name)
for path in [W/'build.json',W/'copy-standard.txt',ORIG/'models.json',W/'before.json',W/'saved.json',HERE/'README.md']:
    if path.is_file():retain(path,root/path.name)
write(W/'published.json',dict(version=HERE.name,source=str(root),files=record,bytes=sum(r['bytes'] for r in record.values())))
print('Saved',len(record),'files',sum(r['bytes'] for r in record.values()),'bytes')
