from pathlib import Path
import json,difflib,hashlib,shutil
tool=Path(__file__).resolve().parent
project=tool.parents[1];job=project/'Work'/tool.name
art=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
index={}
def store(f,sub):
    d=art/sub
    digest=hashlib.sha256(f.read_bytes()).hexdigest()
    if d.exists() and hashlib.sha256(d.read_bytes()).hexdigest()!=digest:
        d=art/'Revisions'/digest[:12]/sub
    if not d.exists():
        d.parent.mkdir(parents=True,exist_ok=True)
        with f.open('rb') as a,d.open('xb') as b:shutil.copyfileobj(a,b)
    index[d.relative_to(art).as_posix()]=digest
diff=[]
for name in (tool/'runtime_files.txt').read_text().splitlines():
    p=Path('Source/FPSGAME')/name
    a=job/'Before'/name;b=project/p
    store(a,Path('Before')/p);store(b,Path('Release')/p)
    diff+=list(difflib.unified_diff(a.read_text(encoding='utf-8-sig').splitlines(True),b.read_text(encoding='utf-8-sig').splitlines(True),'a/'+p.as_posix(),'b/'+p.as_posix()))
(job/'changes.diff').write_text(''.join(diff),encoding='utf8')
for p in tool.iterdir():
    if p.is_file():store(p,Path('Recipe')/p.name)
for p in list(job.glob('*.json'))+[job/'changes.diff',job/'before/audit_report.json',job/'after/audit_report.json']:
    store(p,Path('Receipts')/p.relative_to(job))
(art/'Files.json').write_text(json.dumps(index,indent=2))
print(len(index),art)
