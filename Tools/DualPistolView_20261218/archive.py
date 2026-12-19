from pathlib import Path
import hashlib,shutil,json
tool=Path(__file__).resolve().parent;project=tool.parents[1];job=project/'Work'/tool.name
archive=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
footage=Path('F:/FPSGAMEData/ArtReviews')/tool.name/'First'
def digest(x):
    with x.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
files=[]
def add(a,r):
    b=archive/r
    if b.exists() and digest(b)!=digest(a):raise FileExistsError(b)
    b.parent.mkdir(exist_ok=True,parents=True)
    if not b.exists():shutil.copy2(a,b)
    files.append(dict(path=Path(r).as_posix(),sha256=digest(a),bytes=a.stat().st_size))
for p in tool.iterdir():
    if p.is_file() and p.suffix in ('.py','.ps1','.md'):add(p,Path('Recipe')/p.name)
for rel in ['Weapons/PistolDualWieldComponent.cpp','Weapons/PistolDualEquipment.cpp','Development/PistolFieldCapture.inl']:
    src=Path('Source/FPSGAME')/rel
    add(project/src,Path('Release')/src)
    add(job/'Before'/src.name,Path('Before')/src)
for p in (job/'Delivery').iterdir():add(p,Path('Delivery')/p.name)
for name in ['build_receipt.json','measurements.json','Native/link.json']:add(job/name,name)
for take in ['V5','R3']:
    for p in (footage/take/'ue_m1911+ue_m1911').glob('*.csv'):add(p,Path('Samples')/take/p.name)
    add(job/'First'/take/'game.log',Path('Samples')/take/'game.log')
out=archive/'Files.json'
if not out.exists():out.write_text(json.dumps(dict(revision=tool.name,raw=str(footage),files=files),indent=2))
print('Archived',len(files),archive)
