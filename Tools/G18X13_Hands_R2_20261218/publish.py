from pathlib import Path
import shutil,hashlib,json
tool=Path(__file__).resolve().parent
project=tool.parents[1];job=project/'Work'/tool.name
base=Path('F:/FPSGAMEData')
art=base/'ArtProduction/SourceAssets/Weapons'/tool.name
review=base/'ArtReviews/Weapons'/tool.name
def digest(path):
    with path.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def issue(dest,files):
    catalog=[]
    for f,rel in files:
        h=digest(f);target=dest/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():
            if digest(target)!=h:raise FileExistsError(target)
        else:
            with f.open('rb')as a,target.open('xb')as b:shutil.copyfileobj(a,b,2**20)
        catalog.append(dict(path=str(rel),bytes=target.stat().st_size,sha256=h))
    (dest/'Files.json').write_text(json.dumps(dict(revision=tool.name,source='G18X13_20261218',files=catalog),indent=2))
    print(dest,len(catalog))
items=[(f,f.name) for f in job.glob('G18_V9_R2_*.blend')]
for d in ('Single','Left','r','l'):
    items.extend((f,f.relative_to(job))for f in (job/d).glob('*.npz'))
items.extend((f,Path('Recipe')/f.name)for f in tool.iterdir()if f.suffix in ('.py','.md'))
items.extend((job/n,n)for n in ('geometry2.npz','joints.json','surfaces.json','measure.json'))
issue(art,items)
issue(review,[(job/n,n) for n in ('G18_R2_X13_Sync.mp4','G18_R2_Hands_Detail.mp4','G18_R2_X13_Sync.json','G18_R2_Hands_Detail.json','contact.jpg','measure.json')]+[(tool/'README.md','README.md')])
