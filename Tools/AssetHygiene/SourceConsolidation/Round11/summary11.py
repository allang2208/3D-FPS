"""Summarize one completed batch. No asset changes or cleanup."""
from switch11 import *
from collections import Counter
record=dict(batch=BATCH,completed=now(),nas=str(NAS),receipts=str(REC),editions={},validation='Isolated Blender 5.1 + stream restoration, no UE or gameplay tests')
tot=Counter()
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
    backups=[load(rec/(prefix+'verified.json')) for prefix in ('','inputs-','master-')]
    group=dict(**completed,archives=backups,unmodifiedScenes=idx['companions'],held=idx['held'],manualRelease=removed,scratchExcluded=tmp,
        directories={p:dict(originals=sum(1 for k,r in rows.items() if not r['stream'] and k.startswith(p+'/')),
            scenes=len(idx['groups'].get(p,[])),references=sum(idx['sources'][s]['images']for s in idx['groups'].get(p,[])))for p in GROUPS[g]})
    require(sha(rec/'routes-before.json')==sha(rec/'routes-after.json'),g)
    routes=load(rec/'routes-after.json')
    report=readresults(rec/'Checks','Released')
    poses=report['A762RightCharge20260922/base/A_A762_reload_empty.blend']['contacts']
    ref=idx['seating_reference']
    require(len(poses)==len(ref)==76 and all(v['frame']==r['frame']for v,r in zip(poses,ref)),g)
    group['cross_weapon']=dict(routes_hash=sha(rec/'routes-after.json'),sharedDonors=len(routes['rifles']['a762_sources']),
        consumers=len(routes['rifles']['consumer_map']),svdMatrixError=routes['svd_inputs']['max_error'],
        svdFingers=len(routes['svd_inputs']['finger_basis']),preservedDual=len(load(rec/'preserved.json')['dual']),
        perGun={k:len(q['bank']) for k,q in routes['rifles']['bindings'].items()}|{'SVD':len(routes['svd']['packages'])},
        seatSamples=len(ref),seatMaxDelta={k:max(abs(v[k]-r[k]) for v,r in zip(poses,ref)) for k in ('angle','distance_mm')})
    record['editions'][g]=group
    for key in ['original_files','protected_inputs','preserved','switched','prior','cost','delta','shared_used','shared_created','references']:
        tot[key]+=completed[key]
    tot['inputFiles']+=backups[1]['files']
    tot['inputStreams']+=backups[1]['streams']
    tot['opens']+=3*completed['switched']
    reread=readresults(rec/'Checks','Released')
    require(reread==readresults(rec/'Checks','TrialCheck') and set(reread)==set(TARGETS[g]),g)
    tot['imageRecords']+=sum(v['images'] for v in reread.values())
    tot['actionRecords']+=sum(v['actions'] for v in reread.values())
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
from related11 import guard_related
guard_related()
record['relatedArchive']=extra=load(REC/'Related/inputs-verified.json')
tot['inputFiles']+=extra['files']
tot['protected_inputs']+=extra['files']+extra['streams']
tot['inputStreams']+=extra['streams']
tot['YzipBytes']+=extra['stored']
tot['YarchiveAndMetadataBytes']+=extra['stored']+sum((NAS/'Related'/('inputs-'+n)).stat().st_size for n in ('manifest.json','verified.json'))
tot['toolAndGuideAllocated']=sum(alloc(q) for q in files(Path(__file__).parent))+alloc(Path(__file__).parent.parent/'Round11.md')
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
