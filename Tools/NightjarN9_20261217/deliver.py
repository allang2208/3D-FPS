"""Prepare the offline review folder and a single portable source snapshot."""
from pathlib import Path
import json,sys,subprocess,shutil,hashlib,os
import imageio_ffmpeg as ff
tool=Path(__file__).resolve().parent;prj=tool.parents[1];job=prj/'Work'/tool.name
review=job/'Review';pack=job/'Animation'
def write_index():
    data=json.loads((review/'N9_Timeline.json').read_text(encoding='utf8'))
    page=(tool/'player.html').read_text(encoding='utf8').replace('__TIMES__',json.dumps(data,ensure_ascii=False).replace('</','<\\/'))
    (review/'Index.html').write_text(page,encoding='utf8')
    subprocess.run([ff.get_ffmpeg_exe(),'-loglevel','error','-y','-ss','3.94','-t','6.27','-i',str(review/'N9_Edit.mp4'),'-filter_complex','fps=15,scale=608:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=bayer:bayer_scale=4','-loop','0',str(review/'N9_Preview.gif')],check=True)
    print('Review ready',len(data))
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
    payload=json.dumps(dict(version='NIGHTJAR N9 R2',files=manifest),indent=2,ensure_ascii=False)
    if not receipt.exists():receipt.write_text(payload,encoding='utf8')
    print('Published',folder,len(manifest),'files',sum(r['bytes'] for r in manifest),'bytes')
def tree(folder,rel):
    for p in sorted(folder.rglob('*')):
        if p.is_file() and p.suffix not in ('.blend1','.blend2','.pyc','.tmp'):
            yield p,(Path(rel)/p.relative_to(folder)).as_posix()
def archive():
    art=Path(os.environ.get('FPS_WEAPON_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/tool.name/'R2'
    rev=Path(os.environ.get('FPS_WEAPON_REVIEW_ROOT','F:/FPSGAMEData/ArtReviews/Weapons'))/tool.name/'R2'
    publish(rev,tree(review,''))
    paths=[*tree(job/'Body_R2','Model'),*tree(pack,'Animation'),*tree(job/'native','Source/Records')]
    paths.extend((p,'Recipe/'+p.name) for p in tool.iterdir() if p.is_file() and p.suffix in ['.py','.html'])
    paths.append((tool/'README.md','README.md'))
    for key in ['source.json','origin.json','host.json','original.npz','Tight/layout.json','mesh.json']:
        paths.append((job/key,'Source/'+Path(key).name))
    publish(art,paths)
if __name__=='__main__':
    if '--publish' in sys.argv:archive()
    else:write_index()
