"""Archive the completed R5.1 review without modifying the R5 asset family."""
from pathlib import Path
import json,hashlib
here=Path(__file__).resolve().parent
stage=here.parents[1]/'Work'/here.name
prod=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/MotionLibrary_R5_1')
review=Path('F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/MotionLibrary_R5_1')
plans=[]
for folder in [review,prod]:
    if folder.exists():raise FileExistsError(folder)
for key,folder in [('Review',review),('Project',prod)]:
    top=stage/key
    for file in sorted(top.rglob('*')):
        if not file.is_file() or file.suffix.lower() not in ('.jpg','.mp4','.csv','.html','.json','.blend','.pc2'):continue
        plans.append((file,folder,file.relative_to(top)))
plans.append((here/'Review.md',review,Path('Review.md')))
for name in ('srccontacts.npy','srccenters.npy','releasecontacts.npy','releasecenters.npy','release_hands.npy','cuts.json','project.log','polish.log','finish.log'):
    plans.append((stage/name,prod,Path('QA')/name))
for file in sorted(here.iterdir()):
    if file.suffix in ('.html','.py','.md'):plans.append((file,prod,Path('Archive')/file.name))
records={review:[],prod:[]}
for folder in [review,prod]:folder.mkdir(exist_ok=False)
for src,folder,rel in plans:
    tgt=folder/rel;tgt.parent.mkdir(parents=True,exist_ok=True)
    digest=hashlib.sha256()
    with src.open('rb') as a,tgt.open('xb') as b:
        while chunk:=a.read(2**22):
            b.write(chunk);digest.update(chunk)
        records[folder].append({'file':rel.as_posix(),'sha256':digest.hexdigest(),'bytes':b.tell()})
for folder,items in records.items():
    with (folder/'Files.json').open('x',encoding='utf8') as out:
        json.dump(dict(version='DE50X R5.1',frames=13801,files=items),out,indent=2)
    print(folder,len(items),sum(k['bytes'] for k in items),flush=True)
