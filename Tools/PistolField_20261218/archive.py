"""Archive the owned packages, field inserts and captured sequences without duplicating the raw frame sets."""
from dependencies import *
import os
art=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
reviews=Path('F:/FPSGAMEData/ArtReviews')/tool.name
rows=[]
def add(src,rel):
    dst=art/rel
    if dst.exists() and digest(src)!=digest(dst):raise FileExistsError(dst)
    mirror(src,dst)
    rows.append(dict(path=Path(rel).as_posix(),bytes=src.stat().st_size,sha256=digest(src)))
for receipt in ('published.json','seated.json'):
    doc=json.loads((job/receipt).read_text())
    for row in doc['files']:
        rel=row['path']
        add(Path(doc['source'])/rel,Path('Release/Content')/rel)
        if row['before']:add(Path(doc['originals'])/rel,Path('Before/Content')/rel)
    add(job/receipt,receipt)
for name in ('outfit-change.json','build_receipt.json','ue_import.json','seat_save.json','seat.npy','pad.npy','InventoryStandard/ue_desert_eagle.png'):
    add(job/name,name)
for folder in ['Export','Delivery']:
    for src in (job/folder).iterdir():
        if src.is_file():add(src,Path(folder)/src.name)
for run in ['FieldB','FieldC','Final']:
    add(job/run/'summary.json',Path('Samples')/run/'summary.json')
    for src in (reviews/run).glob('*/samples.csv'):add(src,Path('Samples')/run/src.parent.name/'samples.csv')
for p in tool.iterdir():
    if p.is_file() and p.suffix in ('.py','.ps1','.md'):add(p,Path('Recipe')/p.name)
for rel in ('FPSGAMERifleSprintAudit.cpp','Development/PistolFieldCapture.inl','UI/ColdSteelWeaponIcons.cpp','FPSGAMECharacterViewmodel.cpp','Weapons/FPSGunplayAnimInstance.cpp','Weapons/PistolDualEquipment.cpp','Weapons/PistolDualWieldComponent.cpp','Weapons/Kukri/OffhandKukriStrike.cpp','Weapons/Kukri/OffhandKukriComponent.cpp','Weapons/Shield/OffhandShieldPistolBrace.h','Weapons/WeaponOwnershipPreloadSubsystem.cpp','Weapons/PistolMixedCarry.h'):
    rel=Path('Source/FPSGAME')/rel
    old=job/'Before'/rel.name
    if old.exists():add(old,Path('Before')/rel)
    add(root/rel,Path('Release')/rel)
index=art/'Files.json'
if not index.exists():index.write_text(json.dumps(dict(version=tool.name,frames=str(reviews),files=rows),indent=2))
print(art,len(rows),sum(x['bytes'] for x in rows))
