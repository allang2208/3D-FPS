"""Preserve the source versions and build receipt for the pistol offhand axe run."""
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

files=['Weapons/Kukri/OffhandKukriComponent.cpp','Weapons/Kukri/PistolAxeRun.inl']
for f in files:
    rel=Path('Source/FPSGAME')/f
    keep(job/'Before'/rel.name,Path('Before')/rel)
    keep(root/rel,Path('Release')/rel)
clip=Path('SourceAssets/Kukri20261020/Clips/Run.json')
keep(root/clip,Path('Input')/clip)
for f in sorted(tool.iterdir()):
    if f.suffix in {'.py','.ps1','.md'}:keep(f,Path('Recipe')/f.name)
for record in ['Native/link.json','build_receipt.json']:
    if (job/record).is_file():keep(job/record,record)
(archive/'Files.json').write_text(json.dumps(dict(version=tool.name,files=entries),indent=2),encoding='utf-8')
print(len(entries),'files saved to',archive)
