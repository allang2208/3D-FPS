"""Archive the scoped runtime edits, motion recipe and source provenance."""
from pathlib import Path
import hashlib,shutil,json
tool=Path(__file__).resolve().parent;project=tool.parents[1];job=project/'Work'/tool.name
art=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
def sha(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
entries={}
def store(src,dst):
    dst=art/dst
    dst.parent.mkdir(parents=True,exist_ok=True)
    digest=sha(src)
    if dst.exists() and sha(dst)!=digest:
        dst=art/'Revisions'/digest[:12]/dst.relative_to(art);dst.parent.mkdir(parents=True,exist_ok=True)
    if not dst.exists():
        with src.open('rb') as a,dst.open('xb') as b:shutil.copyfileobj(a,b)
    entries[dst.relative_to(art).as_posix()]=digest
for f in tool.iterdir():
    if f.is_file():store(f,Path('Recipe')/f.name)
for name in (tool/'runtime_files.txt').read_text().splitlines():
    store(project/'Source/FPSGAME'/name,Path('Release/Source/FPSGAME')/name)
    old=job/'Before'/name
    if old.exists():store(old,Path('Before/Source/FPSGAME')/name)
for name in ('source.json','motion.json','build_receipt.json','compile_receipt.json','ue_import.json','published.json'):
    f=job/name
    if f.exists():store(f,name)
for folder in ('Single','Export','native','study'):
    for src in sorted((job/folder).rglob('*')):
        if src.is_file() and src.suffix in ('.npz','.fbx','.blend','.json'):store(src,Path('Motion')/src.relative_to(job))
for f in ['rig.npz','Mesh.npz','Basis.npz','Single/idle.npz','Single/idle_empty.npz']:
    store(job.parent/'DesertEagle_Game_20261217'/f,Path('Inputs/DE50_R12')/f)
files=json.loads((job/'published.json').read_text())['files']
for entry in files:
    rel=Path(entry['path'])
    store(project/'Content'/rel,Path('Release/Content')/rel)
(art/'Files.json').write_text(json.dumps(entries,indent=2))
print(len(entries),art)
