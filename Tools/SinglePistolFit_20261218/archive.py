"""Keep the exact before/after files and reproduction notes for the single-pistol fit."""
from publish import *
rows=[]
def add(src,rel):
    dst=art_src/rel
    if dst.exists() and digest(dst)!=digest(src):raise FileExistsError(dst)
    mirror(src,dst);rows.append(dict(path=Path(rel).as_posix(),bytes=src.stat().st_size,sha256=digest(src)))
for row in json.loads((job/'published.json').read_text())['files']:
    rel=row['path']
    add(stage/rel,Path('Release/Content')/rel)
    add(before/rel,Path('Before/Content')/rel)
for p in sorted(tool.iterdir()):
    if p.is_file() and p.suffix in ('.py','.ps1','.md'):add(p,Path('Recipe')/p.name)
for rel in ['inputs.json','fit_save.json','published.json','comparison.json','SprintFit.png','build_receipt.json','InventoryGrip/icon.log','mirrored.npz']:
    add(job/rel,rel)
for sub in ('Export','InventoryStandard','InventoryFitted'):
    for p in (job/sub).glob('*'):
        if p.is_file() and p.suffix in ('.png','.json','.fbx','.log') and p.name!='console.log':add(p,p.relative_to(job))
for rel in ['Weapons/FPSGunplayAnimInstance.cpp','UI/ColdSteelWeaponIcons.cpp','UI/ColdSteelIconResources.cpp','UI/ColdSteelIconGrip.h','Weapons/ShotgunAttachmentAuditCommandlet.cpp','Weapons/SinglePistolSprintReview.h']:
    fn=Path(rel)
    if (job/'SourceBefore'/fn.name).exists():add(job/'SourceBefore'/fn.name,Path('Before/Source/FPSGAME')/rel)
    add(root/'Source/FPSGAME'/rel,Path('Release/Source/FPSGAME')/rel)
import re
stats=[]
pattern=r'SINGLE_GRIP (\w+) left=(\d) empty=(\d) count=(\d+) travel_cm=([.\d]+) error_mm=([.\d]+) turn_deg=([.\d]+) scale_delta=([.\d]+) support_mm=([.\d]+)'
for tag,l,e,total,dist,err,angle,scale,support in re.findall(pattern,(job/'InventoryGrip/icon.log').read_text(encoding='utf-8-sig',errors='replace')):
    stats.append(dict(item=tag,left=bool(int(l)),empty=bool(int(e)),samples=int(total),travel_cm=float(dist),palm_error_mm=float(err),angle_deg=float(angle),scale_delta=float(scale),support_error_mm=float(support)))
report=dict(method='UE animation instance in preview world. No PIE or player save.',poses=stats,samples=sum(s['samples'] for s in stats))
(job/'native.json').write_text(json.dumps(report,indent=2))
add(job/'native.json','native.json')
receipt=art_src/'Files.json'
if not receipt.exists():receipt.write_text(json.dumps(dict(revision=tool.name,files=rows),indent=2),encoding='utf8')
print('Archived',len(rows),art_src,flush=True)
