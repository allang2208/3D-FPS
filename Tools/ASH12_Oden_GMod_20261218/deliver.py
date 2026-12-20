"""Deliver this offline revision to F: without altering game assets or another batch."""
from pathlib import Path
import json,os,shutil,hashlib
tool=Path(__file__).resolve().parent
project=tool.parents[1]
work=project/'Work'/tool.name
data=Path(os.environ.get('FPS_DATA_ROOT','F:/FPSGAMEData'))
batch='ASH12_Oden_20261218'
rev=os.environ.get('ASH12_ODEN_TAKE','R1')
if not rev.isalnum():raise ValueError(rev)
art=data/'ArtProduction/SourceAssets/Weapons'/batch/rev
review=data/'ArtReviews/Weapons'/batch/rev
receipt=data/'ArtProduction'/batch/rev
if any(p.exists() for p in (art,review,receipt)):raise RuntimeError('Choose a new ASH12_ODEN_TAKE. Existing takes are preserved.')
catalog={}
media=[]
for tag in ('Showcase','Compare','OT','EX','RL','Magazine'):
    stem=work/'Review'/('ASH12_'+tag)
    catalog[tag]=json.loads(stem.with_suffix('.json').read_text('utf8'))
    media.extend([stem.with_suffix('.json'),stem.with_suffix('.mp4')])
page=(tool/'player.html').read_text(encoding='utf-8-sig').replace('__CATALOG__',json.dumps(catalog,ensure_ascii=False))
(work/'Review/Index.html').write_text(page,encoding='utf8')
media.extend(work/'Review'/file for file in ['Index.html','ASH12_Compare.gif','ASH12_Compare_24.jpg','ASH12_Compare_99.jpg','ASH12_Compare_154.jpg','EX_inspect_94.jpg','RL_inspect_94.jpg','OT_inspect_94.jpg'])
files=[]
for subdir in ('Audio','OT','EX','RL'):
    folder=work/'Animation'/subdir
    for src in folder.rglob('*'):
        if src.is_file() and src.suffix.lower() in ('.fbx','.blend','.npz','.npy','.wav','.json'):
            files.append((src,art/src.relative_to(work)))
for name in ['source.json','mesh.json']:
    files.append((work/name,art/'Recipe'/name))
for src in (work/'native').glob('*.npz'):
    files.append((src,art/'Recipe/native'/src.name))
for src in media:files.append((src,review/src.name))
info=dict(batch=batch,revision=rev,game_imported=False,runtime_tested=False,source=tool.relative_to(project).as_posix(),
          library=str(art),review=str(review),files=[])
for src,dest in files:
    dest.parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(src,dest)
    with dest.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    info['files'].append(dict(path=dest.relative_to(data).as_posix(),bytes=dest.stat().st_size,sha256=digest))
receipt.mkdir(exist_ok=False,parents=True)
(receipt/'offline.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
print('Offline files',len(files),sum(x['bytes'] for x in info['files']),review/'Index.html')
