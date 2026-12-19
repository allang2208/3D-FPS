from dependencies import *
dest=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
rows=[]
def retain(src,rel):
    dst=dest/rel
    if dst.exists() and digest(dst)!=digest(src):raise FileExistsError(dst)
    mirror(src,dst)
    rows.append(dict(path=Path(rel).as_posix(),bytes=src.stat().st_size,sha256=digest(src)))
for rel in ['source.json','take.npz','ue_import.json','inputs.json','published.json','build_receipt.json']:
    retain(job/rel,rel)
for rootdir in ['Export','M1911','PitViper2011']:
    for f in (job/rootdir).rglob('*'):
        if f.is_file() and f.suffix in ('.json','.blend','.fbx','.npz'):retain(f,f.relative_to(job))
for f in tool.iterdir():
    if f.suffix in ('.md','.py','.ps1'):retain(f,Path('Recipe')/f.name)
for row in json.loads((job/'published.json').read_text())['files']:
    retain(stage/row['path'],Path('Release/Content')/row['path'])
for name in ['FPSGAMECharacter.cpp','FPSGAMECharacterActionPose.cpp','FPSGAMECharacterInitialization.cpp','FPSGAMECharacterCamera.cpp','Weapons/PistolTacticalSprint.h','Weapons/PistolTacticalSprint.cpp','Weapons/PistolTacticalCamera.inl','Weapons/FPSGunplayAnimInstance.h','Weapons/FPSGunplayAnimInstance.cpp','Weapons/FPSGAMECharacterPistolLocomotion.cpp','Weapons/PistolDualEquipment.cpp','Weapons/PistolDualWieldComponent.cpp','Weapons/WeaponOwnershipPreloadSubsystem.cpp']:
    rel=Path('Source/FPSGAME')/name
    before=job/'Before'/rel.name
    if before.exists():retain(before,Path('Before')/rel)
    retain(root/rel,Path('Release')/rel)
receipt=dest/'Files.json'
if not receipt.exists():receipt.write_text(json.dumps(dict(version=tool.name,files=rows),indent=2),encoding='utf8')
print('Archived',len(rows),'files',dest)
