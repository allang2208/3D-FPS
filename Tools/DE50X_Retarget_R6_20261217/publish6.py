"""Create only the new R6 production and review directories."""
from pathlib import Path
import json,hashlib
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'/here.name
production=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Direct_R6')
review=Path('F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Direct_R6')
if production.exists() or review.exists():raise FileExistsError('Target exists; no merging into earlier versions')
batch=[]
for src in (work/'Project').iterdir():
    if src.is_file() and src.suffix in ['.blend','.fbx','.csv','.json']:batch.append((src,production,src.name))
for src in (work/'Review').iterdir():
    if src.is_file() and src.suffix in ['.png','.mp4','.jpg','.json']:batch.append((src,review,src.name))
for src in here.iterdir():
    if src.is_file() and src.suffix in ['.py','.md','.html']:batch.append((src,production,'Recipe/'+src.name))
for name in ['Index.html','Notes.md']:batch.append((here/name,review,name))
batch.extend([(here/'Rig.md',production,'Rig.md'),(work/'R6_pairs.npz',production,'Evidence/R6_pairs.npz'),(work/'lastRead_pairs.npz',production,'Evidence/lastRead_pairs.npz')])
targets={production:[],review:[]}
for target in targets:target.mkdir(exist_ok=False)
for src,target,name in batch:
    path=target/name;path.parent.mkdir(parents=True,exist_ok=True)
    h=hashlib.sha256()
    with src.open('rb') as r,path.open('xb') as f:
        while x:=r.read(4194304):
            f.write(x);h.update(x)
        targets[target].append(dict(path=name,size=f.tell(),sha256=h.hexdigest()))
for d,records in targets.items():
    with (d/'Files.json').open('x',encoding='utf8') as f:json.dump(dict(release='R6 / reload P0',frames=391,records=records),f,indent=2)
    print('RELEASE',d,len(records),sum(i['size'] for i in records),flush=True)
