"""Classify exact retirement scope and inspect UE import records before any isolation."""
from migrate19 import *
from collections import Counter
def review(g):
    doc=scope(g);rows=base(g)
    before=set(map(Path,doc['candidates']))
    require(len(before)=={'HG01':8,'HG02':16,'HG03':8,'HG04':16,'HG05':13,'HG06':174}[g],g)
    if g=='HG01':
        proof=load(WORK/g/'superseded.json');require(before=={Path(x['old'])for x in proof},g)
        for x in proof:
            require(sha(Path(x['new']))==x['current']and sha(Path(x['old']))==x['sha']and Path(x['package']).is_file(),x)
    if g=='HG02':
        proof=load(WORK/g/'release-candidates.json')
        require(before=={Path(x['path'])for x in proof},g)
        for x in proof:require('Release'in Path(x['path']).parts and sha(Path(x['path']))==x['historical']!=sha(Path(x['live'])),x)
    if g=='HG03':require(all(p.is_relative_to(D)and 'BeforePackages'in p.parts and p.suffix=='.uasset'for p in before),g)
    if g=='HG04':require(all(p.is_relative_to(W/'DesertEagleArt20261216')and p.suffix=='.fbx' and re.search(r'_R(?:6|7|8|9|10|11)$',p.parent.name)for p in before),g)
    if g=='HG05':require(all(p.is_relative_to(W/'DW715_Basilisk_20261219/R1')and p.suffix in ('.blend','.fbx')for p in before),g)
    if g=='HG06':
        require(all((p.is_relative_to(D)and any(n.startswith('Before')and n!='BeforeAuthored'for n in p.parts))or p.is_relative_to(W/'RSH12ForegripDraw_20261222/R1')or p.is_relative_to(W/'RSH12ForegripDraw_20261222/Backup_R1')for p in before),g)
    for guest in GUN:
        s=scope(guest);require(not before&set(map(Path,s['protected'])),(g,guest,'protected'))
        if guest!=g:require(not before&set(map(Path,s['extras']+s['candidates'])),(g,guest,'other consumer'))
    for p in before:
        require(plain(p)and (p.is_relative_to(D)or p.is_relative_to(P))and not p.is_relative_to(UE)and allowed(p),p)
        guard(p);v=rows[rel(p)];require(sha(p)==v['sha256']and all(v[k0]==x for k0,x in ident(p).items()),p)
    # Remove the only obsolete standalone six-rig reimporter. Step 11b now owns this task.
    if g=='HG01':
        require(STEP3C.is_file() and 'FBX_SplitBolt_Upgraded'in code(STEP3C)and (SPLIT/'step11b_import_and_qa_45acp_rounds_ue5.py').is_file(),g)
        require(all(rel(STEP3C)not in base(n)for n in GUN if n!=g),STEP3C)
        before.add(STEP3C)
    return before
def imports(g):
    targets=review(g);members=base(g);links=[];hazards=[]
    by_name=collections.defaultdict(list)
    for p in targets:by_name[p.name.lower()].append(p)
    for n,row in members.items():
        q=Path(row['path'])
        if row['stream']or not q.is_relative_to(UE)or q.suffix!='.uasset':continue
        raw=q.read_bytes().replace(b'\0',b'')
        for match in set(re.findall(rb'RelativeFilename"\s*:\s*"([^"]{1,540})"',raw)):
            ref=match.decode('utf8',errors='replace').replace('\\','/')
            links.append([n,ref])
            if Path(ref).name.lower()not in by_name:continue
            loc={Path(os.path.abspath(parent/ref))for parent in ((ROOT/'Content'/q.relative_to(UE)).parent,q.parent,ROOT)}
            for p in by_name[Path(ref).name.lower()]:
                if p in loc:hazards.append([n,rel(p)])
                elif ref.lower().endswith('/'.join(p.parts[-4:]).lower()):
                    active=Path(os.path.abspath((ROOT/'Content'/q.relative_to(UE)).parent/ref))
                    require(active.is_file()and active not in targets and sha(active)!=sha(p)and rel(active)in members,active)
                    print('Distinct import and historical copy',rel(active),rel(p),flush=True)
    print(now(),g,'links',len(links),'direct',len(hazards),str(hazards[:2])[:325],flush=True)
    if 'record'in sys.argv:dump(work(g)/('import-verified.json'if g in ('HG01','HG06')else 'import-records.json'),dict(links=sorted(links),direct=sorted(hazards)))
if __name__=='__main__':
    for g in sys.argv[1:]:
        if g in GUN:
            try:imports(g)
            except Exception as exc:print(g,repr(exc)[:312],flush=True)
