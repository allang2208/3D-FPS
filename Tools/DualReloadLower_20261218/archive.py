"""Snapshot only the pair reload production files and the build records."""
from pathlib import Path
import hashlib, json, shutil

tool = Path(__file__).resolve().parent
root = tool.parents[1]
work = root / 'Work' / tool.name
archive = Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons') / tool.name
entries = []

def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def retain(src, rel):
    dst = archive / rel
    sha = digest(src)
    if dst.exists() and digest(dst) != sha:
        raise FileExistsError(dst)
    dst.parent.mkdir(exist_ok=True, parents=True)
    if not dst.exists():
        shutil.copy2(src, dst)
    entries.append(dict(file=rel.as_posix(), bytes=src.stat().st_size, sha256=sha))

for name in ('PistolDualWieldComponent.h', 'PistolDualWieldComponent.cpp', 'PistolDualEquipment.cpp'):
    rel = Path('Source/FPSGAME/Weapons') / name
    retain(work / 'Before' / name, 'Before' / rel)
    retain(root / rel, 'Release' / rel)
for path in sorted(tool.iterdir()):
    if path.suffix in ('.py', '.ps1', '.md'):
        retain(path, Path('Recipe') / path.name)
for rel in map(Path, ('Native/units.json', 'Native/link.json','build_receipt.json')):
    if (work / rel).exists():
        retain(work / rel, rel)
manifest = archive / 'Files.json'
manifest.write_text(json.dumps(dict(version=tool.name, files=entries), indent=2),encoding='utf-8')
print(len(entries),manifest)
