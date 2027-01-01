"""Report approved items separately from superseded index/recipe bytes and temporary builds."""
from release13 import *
from collections import Counter
doc={'batch':BATCH,'completed':now(),'groups':{},'nas':str(NAS),'receipts':str(REC),'ue_run':False}
tot=Counter()
for g in FAMILIES:
    r=REC/g
    report=load(r/'eligible.json')
    require(not binroot(g).exists()and not (WORK/g).exists(),g)
    removed=load(r/'retired.json');scratch=load(r/'scratch-released.json')
    require(sha(r/'scratch.json').upper()==scratch['Proof'] and sha(r/'quarantine.json').upper()==removed['Proof'],g)
    require(report['pre']==report['post'] and report['prior']==removed['Allocated'],g)
    for k,h in report['published'].items():require(sha(Path(k))==h,k)
    manifest=load(r/'quarantine.json')
    require({str(base(g)/k)for k in scope(g)}=={r['original']for r in manifest.values()if r['kind']=='approved'},g)
    require(all(not Path(row['original']).exists()for row in manifest.values()if row['kind']!='index'),g)
    versions=load(r/'protected.json')
    for role in ('active','inputs'):
        for name,h in versions[role].items():require(sha(Path(name))==h,name)
    records=[]
    for prefix in ('','inputs-','master-'):
        receipt(g,prefix)
        mark=load(r/(prefix+'verified.json'));records.append(mark)
        tot['archiveCount']+=1;tot['nasZIP']+=mark['stored'];tot['nasMeta']+=sum((NAS/g/(prefix+n)).stat().st_size for n in ('manifest.json','verified.json'))
        tot['originals'if not prefix else prefix+'files']+=mark['files']
    doc['groups'][g]=dict(**report,retired=removed,scratchReleased=scratch,archives=records)
    tot.update(report['kind'])
    for k in ('prior','cost','direct','delta'):tot[k]+=report[k]
    tot['temporaryExcluded']+=scratch['Allocated']
    tot['net'+base(g).drive[0]]+=report['delta']
    print(g,report['files'],report['direct'],report['delta'],round(report['delta']/2**20,3))
require(tot['approved']==312,'scope')
tot['tool_and_guide']=sum(alloc(q)for q in files(HERE))+alloc(HERE.parent/'Round13.md')
tot['records']=sum(alloc(p)for p in files(REC))
tot['netD']-=tot['tool_and_guide']
tot['netF']-=tot['records']
tot['nas']=tot['nasZIP']+tot['nasMeta']
doc['totals']=tot
doc['basis']='NTFS file allocations. Deducts replacements, new profiles, tools, guide and receipts. Excludes independent work directories and unrelated volume noise. Shared document edits not metered separately.'
estimate=0
for i in range(6):
    tot['summary']=estimate
    tot['netFIncludingSummary']=tot['netF']-estimate
    tot['netDF']=tot['netD']+tot['netFIncludingSummary']
    raw=json.dumps(doc,ensure_ascii=False,indent=1).encode()
    size=((len(raw)+4095)//4096)*4096
    if size==estimate:break
    estimate=size
out=REC/'completed.json'
with out.open('xb')as f:f.write(raw)
require(load(out)==doc and alloc(out)==estimate,out)
print(dict(tot));print('net MiB',tot['netDF']/2**20,'NAS GiB',tot['nas']/2**30)
