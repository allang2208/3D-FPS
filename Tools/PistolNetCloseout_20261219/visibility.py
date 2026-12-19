"""Parse each switch frame from -PistolHands. NullRHI checks visibility flags and sections, never rendered pixels."""
from snapshot import job, json, re
import sys
from itertools import product
src=job/(sys.argv[1] if len(sys.argv)>1 else 'hands')
report=json.loads((src/'audit_report.json').read_text(encoding='utf-8-sig'))
phases=['1P','Enter3P','3P','BackTo1P','BackTo3P']
groups={}
timing=None
for line in (src/'ue.log').read_text(encoding='utf-8',errors='replace').splitlines():
    if 'PISTOL_TIMING ' in line:
        timing=dict((name,int(n)) for name,n in re.findall(r'(\w+)=(\d+)',line.split('PISTOL_TIMING ')[1]))
    if 'PISTOL_VIEW ' in line:
        key=tuple(line.split('PISTOL_VIEW ')[1].split())
        assert key not in groups
        groups[key]={p:[] for p in phases}
    if 'VIP_HANDS HeavyTactical_' not in line:continue
    row=line.split('VIP_HANDS ')[1]
    suit,phase,mesh,_,parent=row.split()[:5]
    assert suit==key[1]
    visible,hidden,nosee,only,lod=map(int,re.findall(r'(?:visible|hidden|ownerNoSee|onlyOwner|LOD)=(\d+)',row))
    slots=[[int(x) for x in group.split(',') if x] for group in row.split('sections=')[-1].split('|')[1:]]
    groups[key][phase].append(dict(mesh=mesh,parent=parent,owner=bool(visible and not hidden and not nosee),only=only,lod=lod,slots=slots))
assert report['glove_cases']==16 and not report['glove_anomalies']
assert timing==dict(G18=12,VIPER_SEAT=4,VIPER_DROP=16,DE50_RIGHT=4)
assert set(groups)==set(product(('jason','kaitlin'),('HeavyTactical_Full','HeavyTactical_GlovesOnly'),('M1911','G18','PitViper','DE50')))
observations=[]
for (body,suit,gun),frames in groups.items():
    for phase,rows in frames.items():
        context=(body,suit,gun,phase)
        third=phase.endswith('3P')
        def find(mesh,parent):
            matches=[r for r in rows if r['mesh']==mesh and r['parent']==parent]
            assert len(matches)==1,(context,mesh,parent,len(matches))
            return matches[0]
        def test_pair(world_name,vm_name):
            world=find(world_name,'CharacterMesh0')
            vm=find(vm_name,'AKMViewmodel')
            assert world['owner']==third and not world['only'] and vm['owner']!=third and vm['only'],context
            assert all(all(r['slots']) and len(r['slots'][0])==7 for r in (world,vm)) if 'Gloves' in world_name else all(world['slots']) and all(vm['slots']),context
            return world,vm
        world,vm=test_pair('SK_TS01H_Gloves_'+body.title(),'SK_TS01H_Gloves_M1911')
        if suit.endswith('_Full'):
            test_pair('SK_TS01H_HeavyVest_'+body.title()+'_World','SK_TS01H_Sleeves_M1911')
        allowed=world if third else vm
        assert [r for r in rows if 'SK_TS01H_Gloves_' in r['mesh'] and r['owner']]==[allowed],context
        if not third:
            for r in rows:
                if r['owner'] and r['mesh'].endswith('_Base'):
                    assert not any(set(s) & {0,1,2} for s in r['slots']),(context,r)
        observations.append(dict(body=body,outfit=suit,gun=gun,phase=phase,owner_glove=allowed['mesh'],slots=allowed['slots']))
out=dict(source=src.name,groups=len(groups),samples=len(observations),timing=timing,anomalies=report['glove_anomalies'],network_tested=False,render_tested=False,observations=observations)
(job/'visibility.json').write_text(json.dumps(out,indent=2))
print({k:v for k,v in out.items() if k!='observations'})
