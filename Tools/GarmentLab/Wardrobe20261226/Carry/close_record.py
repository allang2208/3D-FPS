"""Check the final active assembly and persist a compact multi-peer evidence index."""
from close_stage import *
import re,datetime,math,sys
def check(folder):
    net=root/'Network'/folder
    case=net/'ue_special_duty_backpack'
    documents={n:read(case/(n+'.json'))for n in ('client','observer','host','rejoin')}
    assert all(q['guard_robe_and_belt']and q['passed']and not q['rendered']for q in documents.values())
    rows=documents['host']['cases']
    assert [r['phase']for r in rows]==list(range(14))+[13]
    assert all(r['passed']and r['authority_inventory']and r['replicated_slots']for r in rows)
    assert all(r['other_client']and 'transient_rig_safe=1'in r['other_client']for r in rows if r['phase']>=3)
    assert all('transient_rig_safe=1'in r['client']for r in rows)and 'reconnect_restored=1'in rows[-1]['client']
    errors=[]
    for n in documents:
        s=(case/(n+'.log')).read_text(encoding='utf-8',errors='replace')
        assert 'PktLag set to 60'in s and 'PktLoss set to 3'in s and 'BACKPACK_WIRE_MOVE_FAILED'not in s
        if n=='host':assert s.count('BACKPACK_WIRE_RESPAWN')==2
    for r in rows:
        message=r['client']+' '+r['other_client']+' '+r['host_observer']
        for test in ('asset=0','motion=0','bind=0','replicas=-1'):assert test not in message,(r,test)
        errors.extend(float(v)for v in re.findall('seam_cm=([0-9.]+)',message))
    compile_units=['Characters/FPSBodyAssetPreloader.cpp','Characters/FPSBodyOutfitResources.h','Characters/FPSBackpackMotionComponent.cpp','Characters/FPSBackpackContactDiagnostic.cpp','Characters/FPSBackpackLifecycleDiagnostic.cpp','Characters/FPSModularOutfitComponent.cpp','Development/BackpackWireAudit.h','Development/BackpackWireAudit.cpp']
    dll=P/'Binaries/Win64/UnrealEditor-FPSGAME.dll'
    times={f:(P/'Source/FPSGAME'/f).stat().st_mtime for f in compile_units}
    stale=[k for k,t in times.items()if t>dll.stat().st_mtime]
    assert not stale
    log=work/'Close27/compile5.log'
    assert 'Result: Succeeded'in log.read_text(encoding='utf-8-sig')
    cook=read(work/'Close27/cook-review.json')
    text=(P/'Config/DefaultGame.ini').read_text(encoding='utf-8-sig')
    assert all('+DirectoriesToNeverCook=(Path="'+s+'")'in text for s in cook['excluded'])
    assert all(not r['ref'].startswith(p+'/')for p in cook['excluded']for r in read_cached_meshes().values())
    reg=read(P/'Tools/BackpackFit/fit_registry.json')
    updates=read(root/'BackpackFit/affected.json')
    assert all(reg['routes'][r['route']]==r['replacement']for r in updates)
    commands=read(net/'input-hashes.json')
    outcome=dict(host_cases=len(rows),late_observations=sum(bool(r['other_client'])for r in rows),respawns=2,reconnect=True,
        lag_ms=60,loss_pct=3,network_artifacts=str(case),peak_seam_cm=max(errors),dedicated_server_runtime=False,
        rendered=False,profile_fixture=True,udp_local=True,build_exit=0,build_stamp=datetime.datetime.fromtimestamp(dll.stat().st_mtime).isoformat(),stale=stale,
        hashes_unchanged={Path(q['Path']).name:q['Hash'].lower()==sha(Path(q['Path']))for q in commands},
        changed_units=times,signature_count=len(updates),cook_folders=len(cook['excluded']),cook_packages=cook['count'],source_bytes=cook['bytes'],released_bytes=0)
    save(review_dir/'network.json',outcome)
    save(review_dir/'cook.json',cook)
    save(root/'archive.json',dict(status='preserve',files=read(work/'Close27/old_meshes.json'),removed=[],released_bytes=0))
    save(root/'decisions.json',dict(webbing=read(work/'Close27/decision.json'),active=read(root/'applied.json'),no_interactive_editor=True))
    print('CARRY_NETWORK',str(outcome)[:610])
import functools
@functools.lru_cache(maxsize=1)
def read_cached_meshes():return read(review_dir/'final.json')['meshes']
if __name__=='__main__':check(sys.argv[1])
