"""Archive the ASH-12 take and only its integration changes, outside the game content tree."""
from pathlib import Path
import difflib,json,os,shutil,hashlib
tool=Path(__file__).resolve().parent
root=tool.parents[1]
work=root/'Work'/tool.name
data=Path(os.environ.get('FPS_DATA_ROOT','F:/FPSGAMEData'))
take='Game_R1'
art=data/'ArtProduction/SourceAssets/Weapons/ASH12_Oden_20261218'/take
out=data/'ArtProduction/ASH12_Oden_20261218'/take
out.mkdir(exist_ok=True,parents=True)
def archive(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    if dst.exists():
        if src.read_bytes()!=dst.read_bytes():raise RuntimeError(f'Existing version {dst}')
    else:shutil.copy2(src,dst)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for sub in ('Audio','Tracks'):
    for src in (work/sub).rglob('*'):
        if src.is_file():archive(src,art/src.relative_to(work))
for name in ('rigs.json','OT_fit.json','EX_fit.json','RL_fit.json','audio.json','catalog.json'):
    archive(work/name,art/name)
for name in ('installed.json','grip_report.json'):
    if (work/name).is_file():archive(work/name,out/name)
for filename in ('ASH12Oden.h','ASH12OdenAudio.h','ASH12OdenCamera.inl'):
    archive(root/'Source/FPSGAME/Weapons'/filename,out/'Source/FPSGAME/Weapons'/filename)
patch=[]
for f in (work/'Before').rglob('*'):
    if not f.is_file():continue
    rel=f.relative_to(work/'Before')
    now=work/'After'/rel
    diff=difflib.unified_diff(f.read_text('utf8').splitlines(True),now.read_text('utf8').splitlines(True),'a/'+rel.as_posix(),'b/'+rel.as_posix(),n=3)
    patch.extend(diff)
(work/'integration.patch').write_text(''.join(patch),encoding='utf8')
archive(work/'integration.patch',out/'integration.patch')
packages=json.loads((work/'installed.json').read_text('utf8'))
manifest={'source':str(art),'revision':take,'gameplay_tested':False,'source_base':'ASH12_Oden_20261218/R1','files':{}}
for key in packages:
    if not key.startswith('/Game/Weapons/ASH12/Oden_R1/'):raise RuntimeError(key)
    file=root/'Content'/(key[6:]+'.uasset')
    manifest['files'][key]=dict(size=file.stat().st_size,sha256=sha(file))
(out/'packages.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
print('Archived',len(packages),'packages, receiving folder',out)
