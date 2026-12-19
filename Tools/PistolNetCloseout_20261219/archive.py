"""Record only the scoped, reviewed source, data and readback receipts."""
from snapshot import *
import difflib
out={}
def keep(f,target):
    d=art/target
    digest=sha(f)
    if d.exists() and sha(d)!=digest:d=art/'Revisions'/digest[:14]/target
    if not d.exists():copy(f,d)
    assert sha(d)==digest
    out[d.relative_to(art).as_posix()]=digest
pairs=[]
for rel in (tool/'runtime_files.txt').read_text().splitlines():
    pairs.append((job/'Before'/rel,Path('Source/FPSGAME')/rel))
cfg=Path('Content/ColdSteelData/modular_outfits.json')
catalog=json.loads((job/'Before/modular_outfits.json').read_bytes())
catalog['body_variants']['kaitlin']['profiles'].update(json.loads((job/'outfits.json').read_bytes()))
assert catalog==json.loads((root/cfg).read_bytes())
pairs.append((job/'Before/modular_outfits.json',cfg))
changes=[]
for old,path in pairs:
    now=root/path
    keep(old,Path('Before')/path)
    keep(now,Path('Release')/path)
    changes.extend(difflib.unified_diff(old.read_text(encoding='utf-8-sig').splitlines(True),now.read_text(encoding='utf-8-sig').splitlines(True),'a/'+path.as_posix(),'b/'+path.as_posix()))
(job/'changes.diff').write_bytes(''.join(changes).encode())
for row in json.loads((job/'published.json').read_bytes())['packages']:
    for branch,key in [('Before','old'),('Release','new')]:
        p=Path(branch)/'Content'/row['path']
        assert sha(art/p)==row[key]
        out[p.as_posix()]=row[key]
for f in tool.iterdir():
    if f.is_file():keep(f,Path('Recipe')/f.name)
for f in [*job.glob('*.json'),*job.glob('editor-build*.log'),job/'changes.diff',job/'models.md',job/'hands_release/audit_report.json',job/'drop_cold.log']:
    keep(f,Path('Receipts')/f.relative_to(job))
log=(job/'hands_release/ue.log').read_text(encoding='utf-8',errors='replace')
trace=job/'hands_release/visibility_trace.log'
trace.write_text('\n'.join(s for s in log.splitlines() if any(t in s for t in ['PISTOL_VIEW','VIP_HANDS','PISTOL_TIMING','TP_IDLE_AND_GLOVES_AUDIT_DONE'])),encoding='utf8')
keep(trace,Path('Receipts')/trace.relative_to(job))
manifest=job/'recovery_manifest.json'
manifest.write_text(json.dumps(out,indent=2))
keep(manifest,Path('Files.json'))
print('Recovery',len(out),'files',len(pairs),'before/after source and data pairs',art)
