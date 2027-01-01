"""Re-read the original backup, build receipts, switched inspection sources, and independent test outputs."""
from match import *
archive=Path('F:/FPSGAMEData/RetiredSources/待转存NAS/武器/手枪/PI-CHECK-R2/20270101-1051')
batches=['0639343691003280381-99e1e4eece8848e49c234e0b0bf94a12','0639343696290796569-cae0c671841d4859a753fe695e0cc1a6',
'0639343705299600239-221ff8211a01472fab128d870d51ea39','0639343705673651968-4074ad6095494f86a9e5dff7b9c6945a',
'0639343747983601720-6d6f48b6b66842a1aa115bc4cb70fa70']
def run():
    before=manage.load(archive/'readback.json')
    for v in before:
        p=archive/v['path']
        verify(p.stat().st_size==v['size']and manage.sha(p)==v['sha'],p)
    old={v['path']:v['sha']for v in before}
    manifest=load('switch')
    switched={}
    for k,x in manifest.items():
        p=ROOT/k
        verify(manage.sha(p)==x['after']and old.get(k)==x['before'],k)
        text=p.read_text(encoding='utf-8-sig')
        verify('RetiredSources'not in text and 'Y:/'not in text and 'PistolChecks-R2-20270101/Draft'not in text,k)
        switched[k]=dict(digest=x['after'],length=p.stat().st_size)
    merged={k:v['concurrentReviewBase']for k,v in load('candidate-integrated').items()if 'concurrentReviewBase'in v}
    verify(set(merged)<=set(switched),'unexpected shared file')
    save('migration',dict(files=switched,retained='No gameplay code, inventory rules, animation, or asset changes. The previous scripts and R1 receipts remain history. Only the named QA paths changed in this build.',adoptedConcurrentEdits=merged,roles={'ammo':'SeedReserves, CarriedAmmo, RebasePistolUpload','body':'EnsureClipGroupBound, six BaseVariants, preserved stable numeric selectors','drop':'owner-specific CaseBody actors, actual seat/eject timings, per-action ownership','matrix':'disposable profile and instance-specific authority paths'}))
    builds={}
    attempts=[manage.load(f)for f in sorted(work.glob('build*.json'))]
    for batch in dict.fromkeys(batches+[x.get('Batch') or x['Id'] for x in attempts]):
        p=ROOT/'Saved/BuildEditor/QueueV2/Results'/(batch+'.json')
        log=manage.load(p)
        builds[batch]={k:log.get(k)for k in ('State','ExitCode','LinkedModule','Reused','LinkActual','ProofStatus','Log','DevLane','SourcesChanged','EndedUtc')}
        builds[batch]['receipt']=manage.sha(p)
    verify(builds[batches[0]]['LinkedModule']and builds[batches[2]]['State']=='Succeeded'and builds[batches[2]]['LinkedModule']and builds[batches[3]]['Reused']and builds[batches[3]]['ProofStatus']=='Revalidated','build evidence')
    verify(attempts[-1]['State']=='Succeeded' and attempts[-1]['ProofStatus'] in ('Ready','Revalidated'),'await final release')
    save('rebuild',dict(builds=builds,private='V4.2 isolated development build, full FPSGAMEEditor target',sourceSet=switched,release='Official project only. Third build command revalidated the immediately preceding linked batch. The failed intermediate build is preserved.'))
    data=load('R2-summary')
    verify(data['ammo']==199 and data['drops']==3059 and len(data['dual']['eagle'])==11 and len(data['dual']['base'])==36,'native proof')
    checks={k:dict(hash=manage.sha(doc/(k+'.json')),n=len(native(k)['checks']),failed=native(k)['failures'])for k in ['AmmoR2','DropsR2','DualR2','ServerR2','FeedsR2','LoadoutsR2','BooksMarkersR3','ReadinessR4','StaffFeedR5','FirstStaffR6']}
    verify(checks['AmmoR2']['failed']==0 and checks['DropsR2']['failed']==0,'core assay')
    verify(len(native('StaffFeedR5')['observations'])==13 and len(native('ReadinessR4')['observations'])==15,'supplemental sample scope')
    save('official',dict(confirmedEntryPoints=True,editorOnly=True,tests=checks,scope='Entry reachability and correct sample ownership only. Unresolved test outcomes stay in the PI case ledger.',allPairs=data['dual']['base'],added=data['dual']['eagle']))
    print('pre/post',len(before),len(manifest),checks)
if __name__=='__main__':run()
