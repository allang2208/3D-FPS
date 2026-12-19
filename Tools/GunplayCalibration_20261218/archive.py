"""Preserve the source versions and build receipt for the Gunplay motion calibration and simultaneous reload."""
from pathlib import Path
import hashlib, json, shutil
root=Path(__file__).resolve().parents[2]
tool=Path(__file__).resolve().parent
job=root/'Work'/tool.name
archive=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
entries=[]
def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def keep(src,rel):
    dest=archive/rel
    sha=digest(src)
    if dest.exists() and digest(dest)!=sha:raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():shutil.copy2(src,dest)
    entries.append(dict(path=Path(rel).as_posix(),bytes=src.stat().st_size,sha256=sha))

files=[
    "Weapons/PistolDualWieldComponent.h",
    "Weapons/PistolDualWieldCombat.cpp",
    "Weapons/PistolDualWieldComponent.cpp",
    "Weapons/FPSGunplayAnimInstance.cpp",
    "Weapons/FPSGunplayAnimInstance.h",
    "FPSGAMECharacterFiring.cpp",
    "Weapons/GunplayRecoilMotion.h",
    "Weapons/GunplayRecoilMotion.cpp",
    "Weapons/PistolRecoilCalibration.inl"
]
for f in files:
    rel=Path('Source/FPSGAME')/f
    if (job/'Before'/rel.name).exists():keep(job/'Before'/rel.name,Path('Before')/rel)
    keep(root/rel,Path('Release')/rel)
for f in sorted(tool.iterdir()):
    if f.suffix in {'.py','.ps1','.md'}:keep(f,Path('Recipe')/f.name)
for record in ('calibration.json','Native/units.json','Native/link.json','build_receipt.json'):
    if (job/record).is_file():keep(job/record,record)
for f in json.loads((job/'calibration.json').read_text(encoding='utf8'))['sources']:
    keep(root/f,Path('Inputs')/f)
# Keep just the original handling references used by the curve generator.
rows=json.loads((root/'Content/ColdSteelData/gunsmith.json').read_text(encoding='utf-8-sig'))['weapons']
ref=[{k:r[k] for k in ('id','base')} for r in rows if r['id'] in ('ue_m1911','ue_pit_viper2011','ue_desert_eagle')]
(job/'reference.json').write_text(json.dumps(ref,indent=2),encoding='utf8')
keep(job/'reference.json','reference.json')
(archive/'Files.json').write_text(json.dumps(dict(version=tool.name,files=entries),indent=2),encoding='utf-8')
print(len(entries),'files saved to',archive)
