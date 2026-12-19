"""Keep the exact motion sources, recipes, source deltas and released packages."""
from dependencies import *
archive=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
files=[]
def retain(path,rel):
    dst=archive/rel;sha=digest(path)
    if dst.exists() and digest(dst)!=sha:raise FileExistsError(dst)
    mirror(path,dst)
    files.append(dict(path=Path(rel).as_posix(),bytes=path.stat().st_size,sha256=sha))
for name in ('donors.json','contact_input.json','r_source.npz','l_source.npz','inputs.json',
        'published.json','outfits.json','ue_import.json','build_receipt.json'):
    retain(job/name,name)
for folder in ('Export','M1911','PitViper2011','DesertEagle'):
    for f in sorted((job/folder).rglob('*')):
        if f.suffix in ('.npz','.fbx','.blend','.json'):retain(f,f.relative_to(job))
for f in sorted(tool.iterdir()):
    if f.suffix in ('.py','.ps1','.md'):retain(f,Path('Recipe')/f.name)
for entry in json.loads((job/'published.json').read_text())['files']:
    rel=Path(entry['path'])
    retain(stage/rel,Path('Release/Content')/rel)
for name in ('PistolPairSprint.h','PistolDualEquipment.cpp','PistolDualWieldComponent.cpp','WeaponOwnershipPreloadSubsystem.cpp','FPSGunplayAnimInstance.cpp','DefaultGame.ini'):
    rel=Path('Config' if name.endswith('.ini') else 'Source/FPSGAME/Weapons')/name
    orig=job/'Before'/name
    if orig.exists():retain(orig,Path('Before')/rel)
    retain(root/rel,Path('Release')/rel)
index=archive/'Files.json'
if not index.exists():index.write_text(json.dumps(dict(version=tool.name,files=files),indent=2))
print('Archived',len(files),'files to',archive)
