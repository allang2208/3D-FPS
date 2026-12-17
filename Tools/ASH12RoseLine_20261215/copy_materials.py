"""Publish the new UE packages at their authored long package names, without replacing existing art."""
from pathlib import Path
import shutil,json
root=Path(__file__).resolve().parents[2]
host=Path('F:/FPSGAMEData/ArtProduction/ASH12RoseLine_20261215/UE_R3/Art')
work=Path('Work/ASH12RoseLine_UE_20261215')
prefix=Path('Content/Weapons/ASH12/RoseLine_R3')
jobs=[]
for key in ('Textures','Materials'):
    for file in (host/prefix/key).glob('*'):
        if file.suffix not in ('.uasset','.ubulk','.uexp'):continue
        target=root/prefix/key/file.name
        if target.exists():
            if target.read_bytes()!=file.read_bytes():raise RuntimeError('Existing different package '+str(target))
            continue
        jobs.append((file,target))
for file,target in jobs:
    target.parent.mkdir(parents=True,exist_ok=True)
    with file.open('rb') as stream,target.open('xb') as out:shutil.copyfileobj(stream,out)
for name in ('materials.json','import_finishes.log'):shutil.copy2(host/work/name,root/work/name)
print('Saved',len(jobs),'new files in',prefix)
