"""Summarize one completed batch. No asset changes or cleanup."""
from switch9 import *
from collections import Counter
record=dict(batch=BATCH,completed=now(),nas=str(NAS),receipts=str(REC),editions={},validation='Isolated Blender 5.1 + stream restoration, no UE or gameplay tests')
tot=Counter()
volumes=set()
for g in GROUPS:
    rec=REC/g
    rows,inputs,master=receipts(g)
    completed=load(rec/'eligible.json')
    ready=load(rec/'ready.json')
    removed=load(rec/'retired.json')
    tmp=load(rec/'scratch-released.json')
    require(sha(rec/'quarantine.json').upper()==removed['Proof'] and not trash(g).exists() and not (WORK/g).exists(),g)
    require(sha(rec/'scratch.json').upper()==tmp['Proof'],g)
    require(sha(Path(completed['index']))==sha(rec/'index.json'),g)
    require(completed['prior']==removed['Allocated'] and removed['Files']==completed['cold_opens'],g)
    idx=load(rec/'index.json')
    volumes.update((base(g).drive,k) for k in idx['images'])
    candidate=[x for x in idx['companions'] if selected(g,x)]
    tot['retainedAKM']+=len(candidate)
    tot['outsideScope']+=len(idx['companions'])-len(candidate)
    tot['inspectedBlenderOpens']+=completed['cold_opens']*3
    tot['protectedInputFiles']+=sum(not r['stream'] for r in inputs.values())
    tot['protectedInputStreams']+=sum(bool(r['stream']) for r in inputs.values())
    marksAtRelease=readresults(rec/'Checks','Released')
    marksAtTrial=readresults(rec/'Checks',label(g)+'Check')
    require(marksAtRelease==marksAtTrial and set(marksAtRelease)==set(idx['sources']),g)
    tot['actionRecords']+=sum(v['actions'] for v in marksAtRelease.values())
    tot['imageRecords']+=sum(v['images'] for v in marksAtRelease.values())
    require(not any('M4' in slot[0].upper() or 'A762' in slot[0].upper() for v in marksAtRelease.values() for slot in v['bindings'].values()),g)
    for p in (rec/'Checks').glob('*.log'):
        if p.name.startswith((label(g)+'Check-','Rebuilt-','Released-')):
            require(not any(x in p.read_text(encoding='utf8',errors='replace').lower() for x in ('error','warning','held ')),p)
    backups=[load(rec/(prefix+'verified.json')) for prefix in ('','inputs-','master-')]
    group=dict(**completed,archives=backups,unmodifiedScenes=idx['companions'],held=idx['held'],manualRelease=removed,scratchExcluded=tmp,
        directories={p:dict(originals=sum(1 for k,r in rows.items() if not r['stream'] and k.startswith(p+'/')),
            scenes=len(idx['groups'].get(p,[])),references=sum(idx['sources'][s]['images']for s in idx['groups'].get(p,[])))for p in GROUPS[g]})
    record['editions'][g]=group
    for key in ['original_files','protected_inputs','preserved','switched','prior','cost','delta','shared_used','shared_created','references']:
        tot[key]+=completed[key]
    tot['unchangedScenes']+=len(idx['companions'])
    tot['streams']+=backups[0]['streams']
    tot['inputBytes']+=backups[0]['bytes']
    tot['masterFiles']+=backups[-1]['files']
    tot['YzipBytes']+=sum(q['stored']for q in backups)
    tot['scratchExcluded']+=tmp['Allocated']
    tot['net'+base(g).drive[0]]+=completed['delta']
# The mapped NAS drive resolves to a UNC path. Count only the recorded members.
tot['YarchiveAndMetadataBytes']=tot['YzipBytes']+sum((NAS/g/(prefix+file)).stat().st_size
    for g in GROUPS for prefix in ('','inputs-','master-') for file in ('manifest.json','verified.json'))
record['routes']=dict(donorPaths=46,consumerRows=61,v4={'AKM':20,'A762':10},before=sha(REC/'routes-before.json'),after=sha(REC/'routes-after.json'))
require(record['routes']['before']==record['routes']['after'],'changed AKM/A762 routes')
record['protectedArchives']={}
for g in ('Donors','Optics'):
    stamp=load(REC/g/'inputs-verified.json')
    require(stamp==load(NAS/g/'inputs-verified.json') and stamp['manifestSHA256']==sha(NAS/g/'inputs-manifest.json')==sha(REC/g/'inputs-manifest.json'),g)
    require((NAS/g/'Inputs.zip').stat().st_size==stamp['stored'],g)
    record['protectedArchives'][g]=stamp
    tot['YzipBytes']+=stamp['stored']
    tot['YarchiveAndMetadataBytes']+=stamp['stored']+sum((NAS/g/('inputs-'+f)).stat().st_size for f in ('manifest.json','verified.json'))
    if g=='Donors':
        tot['protected_inputs']+=stamp['files']+stamp['streams']
        tot['protectedInputFiles']+=stamp['files']
        tot['protectedInputStreams']+=stamp['streams']
tot['distinctTextures']=len({x[1] for x in volumes})
tot['perVolumeTextures']=len(volumes)
tot['toolAndGuideAllocated']=sum(alloc(q) for q in files(Path(__file__).parent))+alloc(Path(__file__).parent.parent/'Round9.md')
tot['netD']-=tot['toolAndGuideAllocated']
tot['receiptsAllocated']=sum(alloc(q) for q in files(REC))
tot['netF']-=tot['receiptsAllocated']
record['totals']=tot
record['basis']='NTFS allocation of affected files only. Excludes temporary closures and simultaneous changes. Shared document edits rounded separately within 0.01 GiB. NAS zip and inventory bytes shown separately.'
estimate=0
for _ in range(5):
    tot['summaryAllocated']=estimate
    tot['netFIncludingSummary']=tot['netF']-estimate
    tot['netDF']=tot['netD']+tot['netFIncludingSummary']
    data=json.dumps(record,ensure_ascii=False,indent=1).encode()
    size=((len(data)+4095)//4096)*4096
    if size==estimate:break
    estimate=size
p=REC/'completed.json'
with p.open('xb') as f:f.write(data)
require(load(p)==record and alloc(p)==estimate,p)
print(dict(tot))
for k in ('netD','netFIncludingSummary','netDF','YarchiveAndMetadataBytes'):
    print(k,round(tot[k]/2**30,5))
