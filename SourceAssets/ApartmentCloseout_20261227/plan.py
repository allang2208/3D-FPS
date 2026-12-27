"""Decide from effective component AND default slot materials. Keep numerical UV IDs intact."""
from collections import defaultdict,Counter
from stage import read,write,base,dirs
def plan(d):
    roots=d['roots']
    by=defaultdict(list)
    for c in d['components'].values():by[c['mesh']].append(c)
    policies={};need=set()
    for p,m in d['meshes'].items():
        if p not in by:
            policies[p]=dict(action='archive',reason='inactive')
            continue
        entries=by[p];slots=set(m['mat'])
        for c in entries:slots.update(c['mat'])
        shaders={d['materials'][i] for i in slots if i}
        flags=[x['flags'] for x in entries]
        blockers=[]
        if None in slots or not shaders: blockers.append('empty')
        if any('STATIC:' not in f['mobility'] or f['disallow_nanite'] for f in flags):blockers.append('moving')
        if not any(f['visible'] and not f['hidden_in_game'] for f in flags):blockers.append('proxy')
        if any(roots[x].get('WORLD_POSITION_OFFSET') for x in shaders):blockers.append('WPO')
        if any('OPAQUE' not in roots[x]['blend_mode'] or roots[x]['two_sided'] for x in shaders):blockers.append('thin/glass')
        if 'COMPLEX_AS_SIMPLE' in m['trace'] or (not any(m['hulls']) and any('NO_COLLISION' not in x['collision'] for x in entries)):blockers.append('trace')
        if any(t in p for t in ('AP7_GymWeightMarks','AP7_OfficeSeams','A27_Exercise','A27_Laundry','TVDisplay','A23_Ridge','A26_Flywheel','A26_Stride')):blockers.append('detail')
        unsupported={x for x in shaders if not roots[x]['used_with_nanite']}
        if any(not x.startswith(tuple('/Game/Props/'+q+'/' for q in dirs)) for x in unsupported):blockers.append('external')
        size=m['tris'][0]
        wide=any(x in p for x in ['A28_Laneways','A28_WestPoint','A28_EastPoint','A28_WestReach','A28_EastReach','A28_Corner','A29_RailYard','A24_CentralArcades','A23_Promenade','A23_Harbor','A23_QuayEdge','A23_WharfEdge','A23_Portico','A23_WestOffice','A23_LanternBase'])
        if m['nan']['enabled']:
            action='retain_nanite'
        elif not blockers and (size>=5000 or (wide and size>=2000)):
            action='nanite';need.update(unsupported)
        elif len(m['tris'])>1:action='keep_lod'
        elif size>=1000 and not any(x!='external' for x in blockers):action='lod'
        else:action='keep_single'
        distant=all(not f['visible_in_ray_tracing'] and not f['affect_distance_field_lighting'] for f in flags) and all('NO_COLLISION' in x['collision'] for x in entries)
        policies[p]=dict(action=action,reason=','.join(blockers) or ('wide' if wide else 'size'),shaders=sorted(shaders),raster_only=distant and any(k in p for k in ('ApartmentR24/','ApartmentR28/','ApartmentR29/','ApartmentR23/Harbor/')))
    return dict(policy=policies,materials=sorted(need))
if __name__=='__main__':
    data=plan(read(base/'pass00/scene.json'))
    write(base/'plan.json',data)
    print(Counter(k['action'] for k in data['policy'].values()))
    print([x.split('/')[-1] for x in data['materials']])
    print([(p.split('/')[-1],x['reason']) for p,x in data['policy'].items() if x['action']=='keep_single' and x['reason'] not in ('size','moving','proxy')][:25])
    print('ray exclusions',sum(x.get('raster_only',False) for x in data['policy'].values()))
