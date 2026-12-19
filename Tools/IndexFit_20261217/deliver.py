"""Prepare the offline review folder and a single portable source snapshot."""
from pathlib import Path
import json,sys,subprocess,shutil,hashlib,os
import imageio_ffmpeg as ff
tool=Path(__file__).resolve().parent;prj=tool.parents[1];job=prj/'Work'/tool.name
review=job/'Review';pack=job/'Animation'
def digest(f):
    with f.open('rb') as reader:return hashlib.file_digest(reader,'sha256').hexdigest()
def publish(folder,paths,version):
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
    payload=json.dumps(dict(version=version,files=manifest),indent=2,ensure_ascii=False)
    if not receipt.exists():receipt.write_text(payload,encoding='utf8')
    print('Published',folder,len(manifest),'files',sum(r['bytes'] for r in manifest),'bytes')
def tree(folder,rel):
    for p in sorted(folder.rglob('*')):
        if p.is_file() and p.suffix not in ('.blend1','.blend2','.pyc','.tmp'):
            yield p,(Path(rel)/p.relative_to(folder)).as_posix()
def archive():
    sources=Path(os.environ.get('FPS_WEAPON_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
    reviews=Path(os.environ.get('FPS_WEAPON_REVIEW_ROOT','F:/FPSGAMEData/ArtReviews/Weapons'))
    script=[(p,'Recipe/'+p.name) for p in sorted(tool.iterdir()) if p.suffix in ('.md','.py')]
    evidence=[(job/k,'Evidence/'+k) for k in ['detail.json','result.json','close-reader.json']]
    for slug,version,clips,base,media in [
        ('NightjarN9_20261217/R5','NIGHTJAR N9 R5',pack,'Animation',review),
        ('DesertEagleArt20261216/Index_R13','DE-50X R13',job/'DE13','',job/'ReviewDE')]:
        publish(sources/slug,[*tree(clips,base),*script,*evidence],version)
        publish(reviews/slug,tree(media,''),version)
if __name__=='__main__' and '--publish' in sys.argv:archive()
