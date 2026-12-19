"""Publish only the new art branch. Existing different releases remain untouched."""
import hashlib,shutil,os,json
from pathlib import Path
tool=Path(__file__).resolve().parent;prj=tool.parents[1];job=prj/'Work'/tool.name
out=job/'Model_R1_1'
root=Path(os.environ.get('FPS_WEAPON_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
dest=root/tool.name/out.name
def copy(path,relative):
    target=out/relative;target.parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(path,target)
for f in tool.iterdir():
    if f.suffix=='.py':copy(f,Path('Recipe')/f.name)
copy(tool/'README.md','README.md')
for rel in ('GMod/study.json','mechanism.json','layer_split.json','ComponentMap.json'):
    copy(job/rel,Path('SourceMotion')/Path(rel).name)
for rel in ('origin.json','host.json','Tight/layout.json'):
    copy(job/rel,Path('RigSource')/Path(rel).name)
def h(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
manifest=[]
for f in sorted(out.rglob('*')):
    if f.is_file() and f.suffix.lower() in ('.blend','.fbx','.glb','.png','.json','.md','.py') and f.name!='Files.json':
        manifest.append(dict(path=f.relative_to(out).as_posix(),bytes=f.stat().st_size,sha256=h(f)))
(out/'Files.json').write_text(json.dumps(dict(version='D9 1911 / Model R1.1',ue_import=False,files=manifest),indent=2))
for item in manifest+[dict(path='Files.json',sha256=h(out/'Files.json'))]:
    f=out/item['path'];t=dest/item['path']
    if t.exists():
        if h(t)==item['sha256']:continue
        raise FileExistsError(t)
    t.parent.mkdir(parents=True,exist_ok=True)
    with t.open('xb') as target,f.open('rb') as source:shutil.copyfileobj(source,target,1024*1024)
print('Archive',dest,'entries',len(manifest),'bytes',sum(r['bytes'] for r in manifest))
