"""Archive the selected, supplied-source R12 take set without replacing any prior version."""
from pathlib import Path
import json,hashlib
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'/here.name
project=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Thumb_R12')
review=Path('F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/Thumb_R12')
if project.exists() or review.exists():
    raise FileExistsError("A Standard_R12 archive exists. Preserve it.")
art={}
film={}
for f in (work/'Project').iterdir():
    if f.is_file() and f.suffix in {'.fbx','.blend','.json','.png','.npz'}:
        art[f.name]=f
for f in (work/'Review').iterdir():
    if f.is_file() and f.suffix in {'.png','.jpg','.json'}:
        film[f.name]=f
for f in (work/'Show').iterdir():
    if f.is_file() and f.suffix in {'.mp4','.jpg','.gif','.png'}:film[f.name]=f
for f in (work/'Project'/'Audio').glob('*.wav'):
    art['Audio/'+f.name]=f
for f in here.iterdir():
    if f.name not in {'options12.py','look12.py','patchlook.py'} and f.is_file() and f.suffix in {'.py','.md','.html'}:
        art['Recipe/'+f.name]=f
art['Recipe/Shell.npz']=work/'Shell.npz'
art['Recipe/GModMotion/study.py']=here.parent/'GModMotion/study.py'
for name in ('Notes.md',):
    film[name]=here/name
for f in ('final.log','rend.log','stillFinal.log','report.log'):
    art['QA/'+f]=work/f
for n in ('empty',):
    art['QA/'+n+'_pairs.npz']=work/(n+'_pairs.npz')
art['Recipe/delta.npy']=work/'delta.npy'
art['Recipe/lever.npz']=work/'lever.npz'
for expected in ['Thumb_Slow.gif','Thumb_Preview.gif','Release_R12.mp4','Notes.md','Blender_6533.png']:
    if expected not in film:raise FileNotFoundError(expected)
for expected in ['ThumbReport.json','DE50X_V9_Standard_R12.blend','SK_R12_Empty_Full.fbx','Audio/empty.wav']:
    if expected not in art:raise FileNotFoundError(expected)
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
        json.dump(dict(version='DE50X V9 Standard R12',date='2026-12-17',files=files),file,ensure_ascii=False,indent=2)
    print(dest,len(files),sum(a['bytes'] for a in files),'bytes',flush=True)
