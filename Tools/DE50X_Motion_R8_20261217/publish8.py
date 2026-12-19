"""Archive the selected, supplied-source R8 take set without replacing any prior version."""
from pathlib import Path
import json,hashlib
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'/here.name
project=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R8')
review=Path('F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Motion_R8')
if project.exists() or review.exists():
    raise FileExistsError("A Standard_R8 archive exists. Preserve it.")
art={}
film={}
for f in (work/'Project').iterdir():
    if f.is_file() and f.suffix in {'.fbx','.blend','.json'}:
        art[f.name]=f
for f in (work/'Review').iterdir():
    if f.is_file() and f.suffix in {'.png','.jpg','.json'}:
        film[f.name]=f
for f in (work/'Show').iterdir():
    if f.is_file() and f.suffix in {'.mp4','.jpg'}:film[f.name]=f
for f in (work/'Project'/'Audio').glob('*.wav'):
    art['Audio/'+f.name]=f
for f in here.iterdir():
    if f.name not in {'close8.py','probe.py'} and f.is_file() and f.suffix in {'.py','.md','.html'}:
        art['Recipe/'+f.name]=f
art['Recipe/GModMotion/study.py']=here.parent/'GModMotion/study.py'
for name in ('Index.html','Notes.md'):
    film[name]=here/name
for f in ('inspectFinal.log','fireFinal2.log','set8.log','stills.log','sound.log','av8.log'):
    art['QA/'+f]=work/f
for n in ('inspect','fire'):
    for f in ('geometry.npz',):
        art['QA/'+n+'/'+f]=work/n/f
for dest,items in [(project,art),(review,film)]:
    for rel,f in items.items():
        if not f.is_file():raise FileNotFoundError(f)
for dest,items in [(project,art),(review,film)]:
    dest.mkdir()
    files=[]
    for rel,f in sorted(items.items()):
        target=dest/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        sha=hashlib.sha256()
        with f.open('rb') as data, target.open('xb') as out:
            for part in iter(lambda:data.read(2**22),b''):
                sha.update(part)
                out.write(part)
        files.append(dict(path=rel,bytes=target.stat().st_size,sha256=sha.hexdigest()))
    with (dest/'Files.json').open('x',encoding='utf8') as file:
        json.dump(dict(version='DE50X V9 Standard R8',date='2026-12-17',files=files),file,ensure_ascii=False,indent=2)
    print(dest,len(files),sum(a['bytes'] for a in files),'bytes',flush=True)
