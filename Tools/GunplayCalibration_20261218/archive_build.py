"""Archive the integrated revision separately from the original gameplay patch."""
from pathlib import Path
import hashlib, json, shutil
tool=Path(__file__).resolve().parent
root=tool.parents[1]
job=root/'Work'/tool.name
archive=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
manifest=json.loads((archive/'Files.json').read_text(encoding='utf8'))
def copy(src, rel):
    dest=archive/rel
    def sha(p):
        with p.open('rb') as stream:
            return hashlib.file_digest(stream,'sha256').hexdigest()
    digest=sha(src)
    if dest.exists() and sha(dest)!=digest:raise FileExistsError(dest)
    dest.parent.mkdir(exist_ok=True,parents=True)
    if not dest.exists():shutil.copy2(src,dest)
    return dict(path=Path(rel).as_posix(),bytes=src.stat().st_size,sha256=digest)
def record(folder,items):
    out=archive/folder/'Files.json'
    out.write_text(json.dumps(dict(files=items),indent=2),encoding='utf8')
    print(len(items),out)
rel=Path('Source/FPSGAME/WorldGeneration/ForestHangingFishSway.cpp')
record('BuildDependency',[copy(job/'Before'/rel.name,Path('BuildDependency/Before')/rel),
                          copy(root/rel,Path('BuildDependency/Release')/rel)])
out=[]
for d in manifest['files']:
    if d['path'].startswith('Release/Source/'):
        rel=Path(d['path'][8:])
        out.append(copy(root/rel,Path('Integrated')/rel))
for f in [job/'build_receipt.json',tool/'build_dependency.md',Path(__file__)]:
    out.append(copy(f,Path('Integrated')/f.name))
record('Integrated',out)
