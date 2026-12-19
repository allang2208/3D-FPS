from pathlib import Path
import shutil,hashlib,json,difflib
tool=Path(__file__).resolve().parent
root=tool.parents[1]; work=root/'Work'/tool.name
dest=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
hashes={}
def save(p,rel):
    out=dest/rel
    out.parent.mkdir(exist_ok=True,parents=True)
    if not out.exists():
        with p.open('rb') as a,out.open('xb') as b:shutil.copyfileobj(a,b)
    if p.read_bytes()!=out.read_bytes():raise ValueError(rel)
    hashes[str(rel)]=hashlib.sha256(out.read_bytes()).hexdigest()
patch=[]
for rel in (tool/'runtime_files.txt').read_text().splitlines():
    a=work/'Before'/rel;b=root/'Source/FPSGAME'/rel
    save(a,Path('Before/Source/FPSGAME')/rel)
    save(b,Path('Release/Source/FPSGAME')/rel)
    patch.extend(difflib.unified_diff(a.read_text(encoding='utf8').splitlines(True),b.read_text(encoding='utf8').splitlines(True),'a/Source/FPSGAME/'+rel,'b/Source/FPSGAME/'+rel))
(work/'changes.diff').write_text(''.join(patch),encoding='utf8')
for f in tool.iterdir():
    if f.is_file():save(f,Path('Recipe')/f.name)
for f in work.iterdir():
    if f.is_file() and f.suffix in ['.json','.diff','.log']:save(f,Path('Receipts')/f.name)
(dest/'Files.json').write_text(json.dumps(hashes,indent=2))
print(len(hashes),dest)
