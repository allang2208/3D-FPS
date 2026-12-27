"""Only exclude wholly superseded wearable directories from cooking. No file removal."""
from close_stage import *
import re
W=work/'Close27'
candidates=read(W/'old_meshes.json')
index=read(W/'whole.json')
def collect():
    hits={}
    match=re.compile(rb'/Game/Characters/(?:ModularOutfit20260924|BackpackFit20261024)/[a-z0-9_./-]+',re.I)
    byname={p.lower():p for p in candidates}
    for tree in ('Source','Config','Content/ColdSteelData','Plugins'):
        for suffix in (['*.json','*.csv']if tree.startswith('Content')else ['*.ini']if tree=='Config'else ['*.cpp','*.h','*.inl','*.ini']):
            for f in (P/tree).rglob(suffix):
                if 'Intermediate'in f.parts or 'Binaries'in f.parts:continue
                data=f.read_bytes().replace(b'\\/',b'/')
                for v in match.findall(data):
                    name=v.split(b'.')[0].decode().lower().rstrip('/')
                    if name in byname:hits.setdefault(byname[name],set()).add(f.relative_to(P).as_posix())
    save(W/'literal_refs.json',{k:sorted(v)for k,v in hits.items()})
    print('Literal sources',len(hits))
def review():
    hard=read(review_dir/'archive_refs.json')
    direct=read(W/'literal_refs.json')
    assert set(hard)==set(candidates)
    selected={};ignored={}
    for branch in index:
        if '/Guard/'in branch:continue
        rows=[k for k in candidates if k.startswith(branch+'/')]
        reason={}
        for pkg in rows:
            external=[r for r in hard[pkg]if r!=pkg]
            if external or pkg in direct:reason[pkg]=external+direct.get(pkg,[])
        if reason:ignored[branch]=reason;continue
        files=[q for q in (P/'Content'/branch[6:]).rglob('*.uasset')]
        if set(rows)!={'/Game/'+q.relative_to(P/'Content').as_posix()[:-7]for q in files}:raise RuntimeError(branch)
        selected[branch]=dict(entries=len(rows),size=sum(candidates[p]for p in rows))
    result=dict(candidates=len(candidates),scanned_bytes=sum(candidates.values()),excluded=selected,not_excluded=ignored,count=sum(q['entries']for q in selected.values()),bytes=sum(q['size']for q in selected.values()))
    save(W/'cook-review.json',result)
    print('Cook review',len(selected),result['count'],result['bytes'],len(ignored))
if __name__=='__main__':{'collect':collect,'review':review}[sys.argv[1]]()
