"""Account only per-build Nanite payloads explicitly attributed to this isolated run by MeshBuilder."""
from stage import *
import re
paths=read(base/'plan.json')['policy']
targets={k for k,v in paths.items() if v['action']=='nanite'}
observed={}
for log in sorted((project/'Work'/r.name).glob('pass01-*.log')):
    entry={}
    for line in log.read_text(encoding='utf8',errors='ignore').splitlines():
        if 'LogStaticMesh:' not in line:continue
        z=re.search(r'Root: GPU size: (\d+) bytes. (\d+) Pages',line)
        if z:entry={'root':int(z[1]),'root_pages':int(z[2])}
        z=re.search(r'Streaming: GPU size: (\d+) bytes. (\d+) Pages',line)
        if z:entry.update(streaming=int(z[1]),stream_pages=int(z[2]))
        z=re.search(r'Total GPU size: (\d+) bytes, Total disk size: (\d+) bytes',line)
        if z:entry.update(total=int(z[1]),disk=int(z[2]))
        if 'Built static mesh [' in line:
            z=re.search(r'(/Game/Props/ApartmentR2[^.\s]+)',line)
            if z and z[1] in targets and 'total' in entry and 'root' in entry and entry['total']==entry['root']+entry.get('streaming',0):
                observed[z[1]]=entry
            entry={}
sums={k:sum(rec.get(k,0) for rec in observed.values())for k in ('root','streaming','total','disk','root_pages','stream_pages')}
print('Read',len(observed),'of',len(targets),sums)
write(r/'budget.json',dict(scope='UE MeshBuilder encoding bytes per mesh, before runtime streaming. Not measured VRAM usage. No textures, conventional fallback or renderer allocations included.',targets=len(targets),observed=len(observed),unreported=sorted(targets-set(observed)),sums=sums,assets=observed))
