"""List or restore one archived file group. No overwrite, no junction traversal, no deletion."""
from pathlib import Path
import argparse,hashlib,json,os,shutil
ap=argparse.ArgumentParser()
ap.add_argument('--receipts',type=Path,default=Path('F:/FPSGAMEData/ArtProduction/StorageLayout/GarmentLabFinal20261222'))
ap.add_argument('--group',type=int)
ap.add_argument('--restore',action='store_true')
args=ap.parse_args()
paths=json.loads((args.receipts/'paths.json').read_text(encoding='utf8'))
data=json.loads((args.receipts/'inventory.json').read_text(encoding='utf8'))
if args.group is None:
    if args.restore:ap.error('Select one group with --group')
    for row in paths:print(row['group'],row['reason'],row['original'])
    raise SystemExit
row=next(r for r in paths if r['group']==args.group)
src=Path(row['trash']);dst=Path(row['original'])
d=Path('D:/FPS3D/FPSGAME');f=Path('F:/FPSGAMEData')
if not any(dst.is_relative_to(x) and dst!=x for x in (d/'Work',d/'SourceAssets',d/'Saved/Automation',d/'Tools',Path('D:/FPS3D/_tools/GarmentLab'),f/'ArtReviews',f/'ArtProduction')):raise RuntimeError('Outside task roots')
tag='GarmentLabFinal20261222'
base=d if dst.drive.upper()=='D:' else f
rel=dst.relative_to(base) if dst.is_relative_to(base) else Path('LocalTools')/dst.name
if src!=base/'trash'/tag/rel or '..' in dst.parts or '..' in src.parts:raise RuntimeError('Unexpected path')
def digest(p):
    with p.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
todo=[]
for item in data['files']:
    if item['group']!=args.group:continue
    target=Path(item['file']);origin=src/target.relative_to(dst)
    if target.resolve()!=target or origin.resolve()!=origin:raise RuntimeError('Link in path '+str(target))
    if digest(origin)!=item['sha256']:raise RuntimeError('Archive changed '+str(origin))
    if os.path.lexists(target):
        if digest(target)!=item['sha256']:raise RuntimeError('Keep changed '+str(target))
        continue
    todo.append((origin,target,item['sha256']))
print(row['reason'],dst,len(todo),'restore' if args.restore else 'dry-run')
if args.restore:
    for origin,target,sha in todo:
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.parent.resolve()!=target.parent:raise RuntimeError('Linked destination')
        with origin.open('rb') as a,target.open('xb') as b:shutil.copyfileobj(a,b,1024*1024)
        if digest(target)!=sha:raise RuntimeError(str(target))
print('Temporary host junctions are recorded only. Recreate the host from the current project.')
