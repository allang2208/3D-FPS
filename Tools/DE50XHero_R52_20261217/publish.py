from pathlib import Path
import hashlib,json
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'/here.name
art=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/IdleReload_R5_2')
review=Path('F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/IdleReload_R5_2')
if art.exists() or review.exists():raise FileExistsError('R5.2 target exists')
plan=[]
for top,dst in [(work/'Rig',art),(work/'Review',review)]:
    for f in top.rglob('*'):
        if f.is_file() and f.suffix.lower() in ('.png','.jpg','.mp4','.blend','.pc2'):
            plan.append((f,dst,f.relative_to(top)))
for p in here.iterdir():
    if p.suffix in ('.py','.md'):plan.append((p,art,Path('Archive')/p.name))
plan.append((here.parent/'GModMotion/study.py',art,Path('Archive/GModMotion/study.py')))
plan.append((here/'Review.md',review,Path('Review.md')))
for n in ('timing.json','old_hits.json','finished_hits.json','idle_hits.json','inbetweens.log','polish.log','master.log','Study/study.json'):
    plan.append((work/n,art,Path('QA')/n))
logs={art:[],review:[]}
for d in logs:d.mkdir(exist_ok=False)
for source,dest,rel in plan:
    path=dest/rel;path.parent.mkdir(parents=True,exist_ok=True)
    h=hashlib.sha256()
    with source.open('rb') as r,path.open('xb') as f:
        while block:=r.read(2**21):h.update(block);f.write(block)
        logs[dest].append(dict(path=rel.as_posix(),size=f.tell(),sha256=h.hexdigest()))
for folder,recs in logs.items():
    with (folder/'Files.json').open('x',encoding='utf8') as f:
        json.dump({'version':'R5.2','entries':recs},f,indent=2,ensure_ascii=False)
    print(folder,len(recs),sum(e['size'] for e in recs))
