"""Compare the camera switch frame with the settled state in the focused glove commandlet."""
from pathlib import Path
import re,json
tool=Path(__file__).resolve().parent
job=tool.parents[1]/'Work'/tool.name
out={}
for step in ('before','after'):
    data=(job/step/'ue.log').read_text(encoding='utf-8',errors='replace')
    audit=json.loads((job/step/'audit_report.json').read_text(encoding='utf-8-sig'))
    rows=[]
    for line in data.splitlines():
        if 'VIP_HANDS HeavyTactical_' not in line:continue
        row=line.split('VIP_HANDS ')[1]
        suit,phase,name,_,parent=row.split()[:5]
        if name not in ('SK_TS01H_Gloves_Jason','SK_TS01H_HeavyVest_Jason_World','SK_TS01H_Gloves_M1911','SK_Jason_Base','SK_TS01H_Sleeves_M1911'):continue
        visible,hidden,nosee,only,lod=map(int,re.findall(r'(?:visible|hidden|ownerNoSee|onlyOwner|LOD)=(\d+)',row))
        slots=[[int(x) for x in group.split(',') if x] for group in row.split('sections=')[-1].split('|')[1:]]
        rows.append(dict(outfit=suit,phase=phase,mesh=name,source=parent,visible_to_owner=bool(visible and not hidden and not nosee),only_owner=only,lod=lod,shown_slots=slots))
    out[step]=dict(rows=rows,settled_anomalies=audit['glove_anomalies'])
def find(pass_name,suit,phase,mesh):
    return next(a for a in out[pass_name]['rows'] if a['mesh']==mesh and a['phase']==phase and a['outfit']==suit)
for suit in ('HeavyTactical_Full','HeavyTactical_GlovesOnly'):
    for phase in ('1P','Enter3P','3P','BackTo1P','BackTo3P'):
        third=phase.endswith('3P')
        world=find('after',suit,phase,'SK_TS01H_Gloves_Jason')
        vm=find('after',suit,phase,'SK_TS01H_Gloves_M1911')
        assert world['visible_to_owner']==third and vm['visible_to_owner']!=third
        assert len(world['shown_slots'][0])==7 and len(vm['shown_slots'][0])==7
        if suit.endswith('_Full'):
            assert find('after',suit,phase,'SK_TS01H_HeavyVest_Jason_World')['visible_to_owner']==third
        if not third:
            lower=next(a for a in out['after']['rows'] if a['mesh']=='SK_Jason_Base' and a['source']=='FirstPersonSharedBody' and a['phase']==phase and a['outfit']==suit)
            assert not any(set(lod) & {0,1,2} for lod in lower['shown_slots'])
    print(suit,'world visible after switch to first person',*[find(k,suit,'BackTo1P','SK_TS01H_Gloves_Jason')['visible_to_owner'] for k in ['before','after']])
out['interactive_play_tested']=False
out['network_tested']=False
(job/'visibility.json').write_text(json.dumps(out,indent=2))
