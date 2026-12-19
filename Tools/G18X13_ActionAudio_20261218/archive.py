"""Retain just this version's packages, runtime files, recipe and build receipts."""
from pathlib import Path
import hashlib,json,shutil
tool=Path(__file__).resolve().parent
project=tool.parents[1]
work=project/'Work'/tool.name
out=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
def sha(p):
    with p.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
files={}
def keep(path,rel):
    digest=sha(path)
    dst=out/rel
    if dst.exists() and sha(dst)!=digest:dst=out/'Revisions'/digest[:12]/rel
    if not dst.exists():
        dst.parent.mkdir(exist_ok=True,parents=True)
        with path.open('rb') as src,dst.open('xb') as dest:shutil.copyfileobj(src,dest)
    files[dst.relative_to(out).as_posix()]=digest
for path in tool.iterdir():
    if path.is_file():keep(path,Path('Recipe')/path.name)
for filename in (tool/'runtime_files.txt').read_text().splitlines():
    rel=Path('Source/FPSGAME')/filename
    if (work/'Before'/filename).exists():keep(work/'Before'/filename,Path('Before')/rel)
    keep(project/rel,Path('Release')/rel)
for filename in ('ue_import.json','spec.json','published.json','build_receipt.json','compile_receipt.json'):
    if (work/filename).is_file():keep(work/filename,filename)
for row in json.loads((work/'published.json').read_text())['files']:
    keep(project/'Content'/row['path'],Path('Release/Content')/row['path'])
for folder in ('Original','Masters'):
    for f in (out/folder).iterdir():keep(f,Path(folder)/f.name)
keep(out/'source.json','source.json')
(out/'Files.json').write_text(json.dumps(files,indent=2))
print(len(files),'entries',out)
