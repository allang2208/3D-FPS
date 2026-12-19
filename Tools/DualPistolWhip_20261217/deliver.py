"""Prepare the offline review folder and a single portable source snapshot."""
from pathlib import Path
import json,sys,subprocess,shutil,hashlib,os
import imageio_ffmpeg as ff
tool=Path(__file__).resolve().parent;prj=tool.parents[1];job=prj/'Work'/tool.name
review=job/'Review';pack=job/'Animation'
def digest(f):
    with f.open('rb') as reader:return hashlib.file_digest(reader,'sha256').hexdigest()
def publish(folder,paths):
    folder.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for file,rel in paths:
        target=folder/rel;target.parent.mkdir(exist_ok=True,parents=True)
        sha=digest(file)
        if target.exists():
            if digest(target)!=sha:raise FileExistsError(target)
        else:
            with target.open('xb') as dst,file.open('rb') as src:shutil.copyfileobj(src,dst,1024*1024)
        manifest.append(dict(path=rel,bytes=file.stat().st_size,sha256=sha))
    receipt=folder/'Files.json'
    payload=json.dumps(dict(version='V9 Dual R3',files=manifest),indent=2,ensure_ascii=False)
    if not receipt.exists():receipt.write_text(payload,encoding='utf8')
    print('Published',folder,len(manifest),'files',sum(r['bytes'] for r in manifest),'bytes')
def tree(folder,rel):
    for p in sorted(folder.rglob('*')):
        if p.is_file() and p.suffix not in ('.blend1','.blend2','.pyc','.tmp'):
            yield p,(Path(rel)/p.relative_to(folder)).as_posix()
master=job/'Master'
shutil.copy2(tool/'Index.html',review/'Index.html')
if '--publish' in sys.argv:
    source=Path(os.environ.get('FPS_WEAPON_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/'DualPistolFit_20261217'/'R3'
    dest=Path(os.environ.get('FPS_WEAPON_REVIEW_ROOT','F:/FPSGAMEData/ArtReviews/Weapons'))/'DualPistolFit_20261217'/'R3'
    publish(dest,tree(review,''))
    shared=[(tool.parent/'DualPistolFit_20261217/effects.py','Shared/R1/effects.py')]
    shared+=[(tool.parent/'DualPistolSpin_20261217'/file,'Shared/R2/'+file) for file in ('motion.py','spin.py','solve.py','takes.py')]
    native=[(f,'Native/'+f.name) for f in (job/k for k in ('l_v5.npz','r_v5.npz','l_gun.npz','r_gun.npz'))]
    publish(source,[*tree(master,'Master'),*shared,*native,*((f,'Recipe/'+f.name)for f in sorted(tool.iterdir()) if f.is_file() and f.suffix in ('.py','.md','.html'))])
